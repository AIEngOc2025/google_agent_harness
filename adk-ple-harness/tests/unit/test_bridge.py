"""Tests unitaires hors ligne du pont ple_bridge (modes mono, bi et budget/timeout)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any

import pytest
from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import PrivateAttr

from app.ple_bridge import solve_with_adk
from tests.unit.test_tools import FakeSession


class ScriptedLlm(BaseLlm):
    """Faux modèle ADK scripté produisant des appels de fonction puis du texte final."""

    _steps: list[Callable[[LlmRequest], LlmResponse]] = PrivateAttr(default_factory=list)
    _delay_sec: float = PrivateAttr(default=0.0)
    _idx: int = PrivateAttr(default=0)

    def __init__(
        self,
        model: str,
        steps: list[Callable[[LlmRequest], LlmResponse]],
        delay_sec: float = 0.0,
    ) -> None:
        """
        @definition : initialise le modèle scripté avec sa liste de réponses séquentielles
        @args/params : model (str) nom du modèle, steps (list) fabriques de LlmResponse, delay_sec (float) latence simulée
        @return : None
        """
        super().__init__(model=model)
        self._steps = list(steps)
        self._delay_sec = delay_sec
        self._idx = 0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        """
        @definition : émet la réponse scriptée suivante pour l'étape courante
        @args/params : llm_request (LlmRequest) requête ADK, stream (bool) indicateur de streaming
        @return : AsyncGenerator[LlmResponse, None] flux contenant une réponse simulée
        """
        if self._delay_sec > 0:
            await asyncio.sleep(self._delay_sec)
        idx = min(self._idx, len(self._steps) - 1)
        self._idx += 1
        yield self._steps[idx](llm_request)


def _fc_response(name: str, args: dict[str, Any]) -> Callable[[LlmRequest], LlmResponse]:
    """
    @definition : construit une fabrique de LlmResponse demandant un appel d'outil
    @args/params : name (str) nom de la fonction, args (dict) arguments JSON
    @return : Callable[[LlmRequest], LlmResponse] fabrique de réponse ADK
    """

    def _build(_req: LlmRequest) -> LlmResponse:
        """
        @definition : génère la LlmResponse avec function_call et métadonnées d'usage
        @args/params : _req (LlmRequest) requête ignorée
        @return : LlmResponse réponse contenant l'appel de fonction
        """
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[
                    types.Part(
                        function_call=types.FunctionCall(name=name, args=args)
                    )
                ],
            ),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=12,
                candidates_token_count=6,
            ),
        )

    return _build


def _text_response(text: str) -> Callable[[LlmRequest], LlmResponse]:
    """
    @definition : construit une fabrique de LlmResponse contenant un texte final
    @args/params : text (str) réponse textuelle finale
    @return : Callable[[LlmRequest], LlmResponse] fabrique de réponse ADK
    """

    def _build(_req: LlmRequest) -> LlmResponse:
        """
        @definition : génère la LlmResponse textuelle avec métadonnées d'usage
        @args/params : _req (LlmRequest) requête ignorée
        @return : LlmResponse réponse textuelle
        """
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=text)],
            ),
            usage_metadata=types.GenerateContentResponseUsageMetadata(
                prompt_token_count=15,
                candidates_token_count=8,
            ),
        )

    return _build


@pytest.mark.asyncio
async def test_solve_with_adk_mono_writes_file_and_returns_text(tmp_path: Path) -> None:
    """
    @definition : vérifie le mode mono-agent avec appel write_workspace_file puis réponse finale
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    session = FakeSession(tmp_path)

    def factory(model_name: str | None) -> ScriptedLlm:
        """
        @definition : instancie le modèle scripté pour le test mono-agent
        @args/params : model_name (str | None) nom demandé
        @return : ScriptedLlm modèle simulé
        """
        return ScriptedLlm(
            model=model_name or "scripted-mono",
            steps=[
                _fc_response(
                    "write_workspace_file",
                    {"path": "submission/mono.txt", "content": "mono_ok=42"},
                ),
                _text_response("Livrable généré : submission/mono.txt"),
            ],
        )

    final_msg = await solve_with_adk(
        session=session,
        mode="mono",
        max_llm_calls=10,
        budget_sec=30,
        model_factory=factory,
    )
    assert "submission/mono.txt" in final_msg
    assert (tmp_path / "submission" / "mono.txt").read_text(encoding="utf-8") == "mono_ok=42"
    assert len(session.usages) >= 2
    assert len(session.logs) >= 1


@pytest.mark.asyncio
async def test_solve_with_adk_bi_workflow_runs_explorer_then_engineer(
    tmp_path: Path,
) -> None:
    """
    @definition : vérifie le mode bi-agent Workflow (explorateur puis ingénieur)
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    (tmp_path / "input.txt").write_text("L=10m\n", encoding="utf-8")
    session = FakeSession(tmp_path)
    created_agents: list[str] = []

    def factory(model_name: str | None) -> ScriptedLlm:
        """
        @definition : fournit un modèle scripté distinct pour l'explorateur puis l'ingénieur
        @args/params : model_name (str | None) nom demandé
        @return : ScriptedLlm modèle simulé selon l'ordre de création
        """
        call_index = len(created_agents)
        created_agents.append(model_name or "scripted-bi")
        if call_index == 0:
            # étape 1 : explorateur appelle list_workspace_files puis résume
            return ScriptedLlm(
                model="scripted-explorer",
                steps=[
                    _fc_response("list_workspace_files", {"max_depth": 2}),
                    _text_response(
                        "DISCIPLINE: structural\nFichier: input.txt\nLivrable: submission/bi.txt"
                    ),
                ],
            )
        # étape 2 : ingénieur écrit le livrable puis conclut
        return ScriptedLlm(
            model="scripted-engineer",
            steps=[
                _fc_response(
                    "write_workspace_file",
                    {"path": "submission/bi.txt", "content": "bi_ok=99"},
                ),
                _text_response("Bi-agent terminé : submission/bi.txt"),
            ],
        )

    final_msg = await solve_with_adk(
        session=session,
        mode="bi",
        max_llm_calls=15,
        budget_sec=30,
        model_factory=factory,
    )
    assert "submission/bi.txt" in final_msg
    assert (tmp_path / "submission" / "bi.txt").read_text(encoding="utf-8") == "bi_ok=99"
    assert len(created_agents) == 2


@pytest.mark.asyncio
async def test_solve_with_adk_budget_and_timeout_fallback(tmp_path: Path) -> None:
    """
    @definition : vérifie le repli propre lorsque le temps restant ou le timeout est dépassé
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    # cas 1 : marge session.time_left inférieure à 60 s
    expired_session = FakeSession(tmp_path, remaining_sec=30.0)
    res_expired = await solve_with_adk(
        session=expired_session,
        mode="mono",
        max_llm_calls=5,
        budget_sec=30,
        model_factory=lambda m: ScriptedLlm(m or "x", [_text_response("jamais")]),
    )
    assert res_expired == "(stopped: budget exhausted)"

    # cas 2 : timeout asynchrone déclenché pendant la génération
    slow_session = FakeSession(tmp_path, remaining_sec=3600.0)
    res_timeout = await solve_with_adk(
        session=slow_session,
        mode="mono",
        max_llm_calls=5,
        budget_sec=0.05,  # type: ignore[arg-type]
        model_factory=lambda m: ScriptedLlm(
            m or "x", [_text_response("tardif")], delay_sec=0.5
        ),
    )
    assert res_timeout == "(stopped: budget exhausted)"
