"""Pont d'exécution entre taskbridge.Session, les agents ADK et le harnais legacy."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from google.adk.agents import BaseAgent
from google.adk.agents.run_config import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.agent import (
    DEFAULT_MODEL,
    create_bi_workflow,
    create_mono_agent,
    normalize_model_name,
)
from app.tools import set_session


def _extract_event_text(event: Any) -> str:
    """
    @definition : extrait le contenu textuel utile d'un événement ADK
    @args/params : event (Any) événement produit par runner.run_async
    @return : str texte extrait ou chaîne vide
    """
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) if content is not None else None
    texts: list[str] = []
    if parts:
        for part in parts:
            text = getattr(part, "text", None)
            if isinstance(text, str) and text.strip():
                texts.append(text.strip())
    if texts:
        return "\n".join(texts)

    # repli sur event.output pour les nœuds Workflow qui émettent une sortie directe
    output = getattr(event, "output", None)
    if isinstance(output, str) and output.strip():
        return output.strip()
    if isinstance(output, dict) and output:
        return json.dumps(output, ensure_ascii=False)
    return ""


async def _safe_log(session: Any, text: str) -> None:
    """
    @definition : journalise un message court sur la session si la méthode log existe
    @args/params : session (Any) session active, text (str) message de progression
    @return : None
    """
    log_fn = getattr(session, "log", None)
    if callable(log_fn):
        with contextlib.suppress(Exception):
            await log_fn(text[:500])


async def _safe_usage(session: Any, model_name: str, event: Any) -> int:
    """
    @definition : transmet les métriques de tokens à la session et indique si un appel LLM a eu lieu
    @args/params : session (Any) session active, model_name (str) nom du modèle, event (Any) événement ADK
    @return : int 1 si usage_metadata est présent, sinon 0
    """
    usage_meta = getattr(event, "usage_metadata", None)
    if usage_meta is None:
        return 0

    prompt_tokens = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
    output_tokens = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
    cached_tokens = int(getattr(usage_meta, "cached_content_token_count", 0) or 0)

    usage_fn = getattr(session, "usage", None)
    if callable(usage_fn):
        with contextlib.suppress(Exception):
            await usage_fn(
                model_name,
                input_tokens=prompt_tokens,
                output_tokens=output_tokens,
                cache_read_tokens=cached_tokens,
            )
    return 1


def _compute_timeout(session: Any, budget_sec: int) -> float:
    """
    @definition : calcule le délai maximal d'exécution en tenant compte de session.time_left
    @args/params : session (Any) session taskbridge, budget_sec (int) plafond configuré en secondes
    @return : float délai effectif en secondes (<= 0 si déjà expiré)
    """
    effective = float(budget_sec)
    time_left_fn = getattr(session, "time_left", None)
    if callable(time_left_fn):
        remaining = time_left_fn()
        if remaining is not None:
            # conservation d'une marge de 60 s avant l'expiration du conteneur
            effective = min(effective, float(remaining) - 60.0)
    return effective


async def solve_with_adk(
    session: Any,
    mode: str = "mono",
    max_llm_calls: int = 90,
    budget_sec: int = 3000,
    model_factory: Callable[[str | None], Any] | None = None,
) -> str:
    """
    @definition : exécute un agent ADK (mono ou bi) sur une session taskbridge PLE
    @args/params : session (Any), mode (str) 'mono' ou 'bi', max_llm_calls (int), budget_sec (int), model_factory (Callable | None)
    @return : str message final produit par l'agent ou repli en cas de dépassement de budget
    """
    if mode not in {"mono", "bi"}:
        raise ValueError(f"Mode ADK invalide : {mode!r} (attendu 'mono' ou 'bi').")

    effective_timeout = _compute_timeout(session, budget_sec)
    if effective_timeout <= 0:
        return "(stopped: budget exhausted)"

    instruction = str(getattr(session, "instruction", "") or "")
    workdir = str(getattr(session, "workdir", "/") or "/")
    model_label = normalize_model_name(os.environ.get("MODEL_NAME") or DEFAULT_MODEL)

    target = (
        create_mono_agent(model_factory=model_factory)
        if mode == "mono"
        else create_bi_workflow(model_factory=model_factory)
    )
    app_name = "adk_ple_harness" if mode == "mono" else "ple_bi"

    # passage par agent= pour LlmAgent et node= pour Workflow (BaseNode)
    if isinstance(target, BaseAgent):
        runner = InMemoryRunner(agent=target, app_name=app_name)
    else:
        runner = InMemoryRunner(node=target, app_name=app_name)

    user_id = "ple_eval"
    adk_session_id = f"ple_{uuid.uuid4().hex[:12]}"
    await runner.session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=adk_session_id,
        state={
            "task_instruction": instruction,
            "workdir": workdir,
        },
    )

    user_message = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text=f"{instruction}\n\nWorkdir: {workdir}"
            )
        ],
    )
    run_config = RunConfig(max_llm_calls=max(1, int(max_llm_calls)))

    token = set_session(session)
    best_text = ""
    llm_calls = 0

    async def _consume_events() -> None:
        """
        @definition : parcourt le flux d'événements du runner ADK jusqu'à terminaison
        @args/params : aucun
        @return : None
        """
        nonlocal best_text, llm_calls
        async for event in runner.run_async(
            user_id=user_id,
            session_id=adk_session_id,
            new_message=user_message,
            run_config=run_config,
        ):
            author = getattr(event, "author", "agent")
            llm_calls += await _safe_usage(session, model_label, event)
            text = _extract_event_text(event)
            if text:
                best_text = text
                await _safe_log(session, f"[{mode}:{author}] {text[:300]}")
            else:
                await _safe_log(session, f"[{mode}:{author}] étape exécutée (calls={llm_calls})")

    try:
        await asyncio.wait_for(_consume_events(), timeout=effective_timeout)
    except TimeoutError:
        await _safe_log(session, f"[{mode}] délai budgétaire atteint ({effective_timeout:.1f}s)")
        return best_text or "(stopped: budget exhausted)"
    except Exception as exc:
        await _safe_log(session, f"[{mode}] interruption : {type(exc).__name__}: {exc}")
        if best_text:
            return best_text
        raise
    finally:
        # restauration propre de la session dans le contexte asynchrone
        CURRENT_SESSION_RESET = token
        from app.tools import CURRENT_SESSION
        CURRENT_SESSION.reset(CURRENT_SESSION_RESET)

    return best_text or "(stopped: budget exhausted)"


async def solve_legacy_bi(
    session: Any,
    max_calls: int = 90,
    budget_sec: int = 3000,
) -> str:
    """
    @definition : exécute le harnais bi-modèle existant de la racine (harness.py)
    @args/params : session (Any) session taskbridge, max_calls (int), budget_sec (int)
    @return : str message final produit par run_bi_model_agent
    """
    repo_root = str(Path(__file__).resolve().parents[2])
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    from openai import AsyncOpenAI
    from harness import run_bi_model_agent

    base_url = (
        os.environ.get("MODEL_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "http://host.docker.internal:8001/v1"
    )
    api_key = (
        os.environ.get("MODEL_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or "sk-placeholder"
    )
    exploration_model = normalize_model_name(
        os.environ.get("EXPLORATION_MODEL")
        or os.environ.get("MODEL_NAME")
        or "gemini-3.8-flash"
    )
    reasoning_model = normalize_model_name(
        os.environ.get("REASONING_MODEL")
        or os.environ.get("MODEL_NAME")
        or "gemini-3.8-flash"
    )

    client = AsyncOpenAI(base_url=base_url, api_key=api_key)
    result = await run_bi_model_agent(
        session=session,
        client=client,
        exploration_model=exploration_model,
        reasoning_model=reasoning_model,
        max_calls=max_calls,
        budget_sec=budget_sec,
    )
    return str(result.get("final_message") or "")


async def solve_session(
    session: Any,
    mode: str = "mono",
    max_calls: int = 90,
    budget_sec: int = 3000,
    model_factory: Callable[[str | None], Any] | None = None,
) -> str:
    """
    @definition : route une session taskbridge vers le mode demandé (mono, bi ou legacy-bi)
    @args/params : session (Any), mode (str), max_calls (int), budget_sec (int), model_factory (Callable | None)
    @return : str message final retourné à l'évaluateur
    """
    if mode == "legacy-bi":
        return await solve_legacy_bi(
            session=session,
            max_calls=max_calls,
            budget_sec=budget_sec,
        )
    return await solve_with_adk(
        session=session,
        mode=mode,
        max_llm_calls=max_calls,
        budget_sec=budget_sec,
        model_factory=model_factory,
    )
