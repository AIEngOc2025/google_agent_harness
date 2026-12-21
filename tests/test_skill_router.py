"""Tests unitaires du routeur de skills par discipline et du harnais bi-modèle."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
import yaml

from eval.synthetic import ScriptedMessage, SyntheticSession
from harness import run_bi_model_agent
from src.skill_router import (
    DISCIPLINE_NAMES,
    MOE_EXPERT_SPECS,
    build_phase2_system_prompt,
    detect_engineering_discipline,
    load_discipline_skill,
    load_moe_expert_skill,
    select_moe_experts,
)


def test_all_four_engineering_skills_load_cleanly() -> None:
    """
    @definition : vérifie que les 4 fichiers SKILL.md se chargent sans frontmatter YAML
    @args/params : aucun
    @return : None
    """
    # parcours des 4 disciplines canoniques
    for discipline, expected_name in DISCIPLINE_NAMES.items():
        body = load_discipline_skill(discipline)
        assert not body.startswith("---")
        assert expected_name in body
        assert "Checklist déterministe pré-`finish`" in body


def test_unknown_discipline_raises_value_error() -> None:
    """
    @definition : vérifie qu'une discipline invalide lève ValueError
    @args/params : aucun
    @return : None
    """
    # test de rejet explicite
    with pytest.raises(ValueError):
        load_discipline_skill("aerospace")


def test_catalog_29_public_tasks_classify_into_expected_disciplines() -> None:
    """
    @definition : vérifie la détection lexicale sur les 29 tâches publiques de dev_set.yaml
    @args/params : aucun
    @return : None
    """
    # chargement du catalogue officiel des 29 tâches
    catalog = yaml.safe_load(Path("eval/dev_set.yaml").read_text(encoding="utf-8"))
    tasks = catalog["tasks"]
    assert len(tasks) == 29

    domain_map = {
        "Civil engineering": "civil",
        "Electrical engineering": "electrical",
        "Mechanical engineering": "mechanical",
        "Structural engineering": "structural",
    }

    # classification purement lexicale (sans domain_hint) à partir du titre et des livrables
    mismatches: List[str] = []
    for task in tasks:
        expected = domain_map[task["domain"]]
        detected = detect_engineering_discipline(
            instruction=f"{task['id']} — {task['title']}",
            file_paths=task.get("deliverables", []),
        )
        if detected != expected:
            mismatches.append(f"{task['id']}: attendu={expected}, obtenu={detected}")

    assert mismatches == []


def test_phase1_tag_and_domain_hint_precedence() -> None:
    """
    @definition : vérifie la priorité de domain_hint puis de la balise DISCIPLINE de Phase 1
    @args/params : aucun
    @return : None
    """
    # priorité à la balise produite par l'explorateur Phase 1
    routed = build_phase2_system_prompt(
        base_prompt="BASE",
        instruction="Generic task statement",
        exploration_summary="DISCIPLINE: electrical\nTables extraites : 32 circuits.",
    )
    assert routed["discipline"] == "electrical"
    assert routed["skill_name"] == "ple-electrical-engineering"
    assert "SKILL SPÉCIALISÉE ACTIVÉE : ple-electrical-engineering" in routed["system_prompt"]

    # priorité supérieure de domain_hint explicite
    overridden = build_phase2_system_prompt(
        base_prompt="BASE",
        instruction="Generic task statement",
        exploration_summary="DISCIPLINE: electrical",
        domain_hint="Structural engineering",
    )
    assert overridden["discipline"] == "structural"


def test_bi_model_agent_routes_phase1_and_injects_skill_in_phase2(
    tmp_path: Path,
) -> None:
    """
    @definition : teste le routage Phase 1 (modèle rapide) -> Phase 2 (modèle fort + skill)
    @args/params : tmp_path (Path) répertoire temporaire pytest
    @return : None
    """
    # création d'un fichier d'entrée dans le workspace temporaire
    (tmp_path / "input.json").write_text(
        json.dumps({"roof_shear_kips": 120}), encoding="utf-8"
    )
    session = SyntheticSession(
        tmp_path,
        "Compute roof diaphragm shears and shear-wall loads for wind.",
    )

    class BiModelMock:
        """Client simulé enregistrant le modèle et le prompt système de chaque appel."""

        def __init__(self) -> None:
            self.chat = SimpleNamespace(completions=self)
            self.recorded: List[Dict[str, Any]] = []

        async def create(self, **kwargs: Any) -> Any:
            call_idx = len(self.recorded)
            self.recorded.append(
                {
                    "model": kwargs["model"],
                    "system": kwargs["messages"][0]["content"],
                    "tool_names": [t["function"]["name"] for t in kwargs["tools"]],
                }
            )
            if call_idx == 0:
                # Phase 1 : lecture d'un fichier d'entrée par le modèle rapide
                msg = ScriptedMessage(
                    call={
                        "id": "p1_read",
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "arguments": json.dumps({"path": "input.json"}),
                        },
                    },
                    content=None,
                )
            elif call_idx == 1:
                # Phase 1 : synthèse structurée identifiant la discipline structure
                msg = ScriptedMessage(
                    content="DISCIPLINE: structural\nCharge vent = 120 kips."
                )
            elif call_idx == 2:
                # Phase 2 : écriture du livrable par le modèle à fort raisonnement
                msg = ScriptedMessage(
                    call={
                        "id": "p2_write",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {
                                    "path": "result.json",
                                    "content": json.dumps({"ok": True}),
                                }
                            ),
                        },
                    },
                    content=None,
                )
            else:
                # Phase 2 : conclusion après génération du livrable
                msg = ScriptedMessage(content="Optimisation structurelle terminée.")

            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    mock_client = BiModelMock()
    result = asyncio.run(
        run_bi_model_agent(
            session=session,
            client=mock_client,
            exploration_model="google/gemini-3.8-flash",
            reasoning_model="google/gemini-4-argon",
            max_calls=150,
            budget_sec=3000,
        )
    )

    # vérifications du routage bi-modèle et de l'injection de la skill structure
    assert result["discipline"] == "structural"
    assert result["skill_name"] == "ple-structural-engineering"
    assert result["phase1_calls"] == 2
    assert result["phase2_calls"] == 2
    assert [c["model"] for c in mock_client.recorded] == [
        "google/gemini-3.8-flash",
        "google/gemini-3.8-flash",
        "google/gemini-4-argon",
        "google/gemini-4-argon",
    ]
    assert "write_file" not in mock_client.recorded[0]["tool_names"]
    assert "write_file" in mock_client.recorded[2]["tool_names"]
    assert "ple-structural-engineering" in mock_client.recorded[2]["system"]
    assert (tmp_path / "result.json").is_file()
    assert (tmp_path / ".ple_scratch" / "working_memory.json").is_file()


def test_site_design_ifc_overrides_misclassified_phase1_tag() -> None:
    """
    @definition : vérifie qu'une tâche IFC site-design reste routée en génie civil malgré une balise Phase 1 erronée
    @args/params : aucun
    @return : None
    """
    # simulation d'une tâche data-center-site-model avec mention MV cables mais ancres IFC fortes
    detected = detect_engineering_discipline(
        instruction="data-center-site-model: design site layout, wetland buffers, berm, and MV cables.",
        file_paths=["docs/ifc_contract.md", "submission/model.ifc"],
        exploration_summary="DISCIPLINE: electrical\nMV cable lengths extracted.",
    )
    assert detected == "civil"


def test_bi_model_agent_stops_after_max_consecutive_gate_rejections(
    tmp_path: Path,
) -> None:
    """
    @definition : vérifie l'arrêt anticipé après 3 rejets consécutifs de gate sans appel d'outil
    @args/params : tmp_path (Path) - répertoire temporaire pytest
    @return : None
    """
    from harness import AgentError

    (tmp_path / "input.txt").write_text("dummy", encoding="utf-8")
    session = SyntheticSession(tmp_path, "Build model.ifc site design.")

    class StubbornClient:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            msg = ScriptedMessage(content="Terminé sans écrire de fichier.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    client = StubbornClient()
    with pytest.raises(AgentError, match="3 consecutive times"):
        asyncio.run(
            run_bi_model_agent(
                session=session,
                client=client,
                max_calls=50,
                max_gate_rejections=3,
            )
        )
    # 1 appel Phase 1 + 3 appels Phase 2 rejetés -> arrêt immédiat à 4 appels
    assert client.calls == 4


def test_moe_experts_load_and_route_by_file_types() -> None:
    """
    @definition : vérifie le chargement des 4 experts MoE et leur routage par type de fichier
    @args/params : aucun
    @return : None
    """
    for expert_name, _, _ in MOE_EXPERT_SPECS:
        body = load_moe_expert_skill(expert_name)
        assert not body.startswith("---")
        assert expert_name in body

    # Cas 1 : mécanique avec .png uniquement -> seul moe-cad-dxf-expert
    mech = select_moe_experts(
        file_paths=["input/A-101.png", "input/E-101.png"],
        instruction="Clash-free MEP routing outputting solution.py",
    )
    assert mech == ["moe-cad-dxf-expert"]

    # Cas 2 : électrique avec .pdf/.xlsx/.dxf -> 3 experts (sans BIM IFC)
    elec = select_moe_experts(
        file_paths=["specs.pdf", "schedule.xlsx", "site.dxf"],
        instruction="Conveyance study",
    )
    assert elec == [
        "moe-spec-docx-expert",
        "moe-spreadsheet-register-expert",
        "moe-cad-dxf-expert",
    ]

    # Cas 3 : structures avec .pdf/.xlsx/.dxf/.ifc/.ply -> les 4 experts + orchestrateur
    routed = build_phase2_system_prompt(
        base_prompt="BASE",
        instruction="Wind diaphragm shear design",
        file_paths=["code.pdf", "loads.xlsx", "plan.dxf", "asbuilt.ifc", "scan.ply"],
    )
    assert routed["discipline"] == "structural"
    assert len(routed["moe_experts"]) == 4
    assert "ORCHESTRATEUR PHASE 2 (ROUTAGE MoE PAR TYPE DE FICHIERS)" in routed["system_prompt"]
    assert "EXPERT MoE ACTIVÉ : moe-spreadsheet-register-expert" in routed["system_prompt"]


def test_bi_model_agent_recovers_from_thinking_only_empty_response(
    tmp_path: Path,
) -> None:
    """
    @definition : vérifie la tolérance aux réponses thinking-only vides avant reprise par outil
    @args/params : tmp_path (Path) - répertoire temporaire pytest
    @return : None
    """
    (tmp_path / "input.txt").write_text("dummy", encoding="utf-8")
    session = SyntheticSession(tmp_path, "Electrical study generating result.json.")

    class ThinkingThenToolClient:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            if self.calls == 1:
                msg = ScriptedMessage(content="Phase 1 ok. DISCIPLINE: electrical")
            elif self.calls == 2:
                # Réponse thinking-only vide en Phase 2 -> doit déclencher relance
                msg = ScriptedMessage(content="   ")
            elif self.calls == 3:
                msg = ScriptedMessage(
                    call={
                        "id": "tc_write",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {
                                    "path": "result.json",
                                    "content": json.dumps({"ok": True}),
                                }
                            ),
                        },
                    },
                    content=None,
                )
            else:
                msg = ScriptedMessage(content="Terminé après relance.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    client = ThinkingThenToolClient()
    result = asyncio.run(
        run_bi_model_agent(
            session=session,
            client=client,
            max_calls=15,
            max_gate_rejections=3,
        )
    )
    assert client.calls == 4
    assert result["phase2_calls"] == 3
    assert (tmp_path / "result.json").is_file()

    # Vérification de l'arrêt après 3 réponses vides consécutives
    from harness import AgentError

    class AlwaysEmptyClient:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            text = "Phase 1 ok" if self.calls == 1 else "  "
            return SimpleNamespace(
                choices=[SimpleNamespace(message=ScriptedMessage(content=text), finish_reason="stop")],
                usage=None,
            )

    empty_client = AlwaysEmptyClient()
    with pytest.raises(AgentError, match="3 consecutive times"):
        asyncio.run(
            run_bi_model_agent(
                session=SyntheticSession(tmp_path, "Electrical study"),
                client=empty_client,
                max_calls=15,
                max_gate_rejections=3,
            )
        )
    assert empty_client.calls == 4


def test_compact_messages_preserves_tool_pairs_and_hook_audit() -> None:
    """
    @definition : vérifie la compaction déterministe, la conservation de [HOOK_AUDIT] et l'intégrité des paires tool
    @args/params : aucun
    @return : None
    """
    from harness import _compact_messages, _estimate_messages_chars

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": "SYSTEM_PROMPT"},
        {"role": "user", "content": "USER_INSTRUCTION"},
    ]
    # Ancien échange avec grosse sortie d'outil + [HOOK_AUDIT] en fin de message
    messages.append(
        {
            "role": "assistant",
            "tool_calls": [
                {"id": "call_old", "type": "function", "function": {"name": "execute_python_code", "arguments": "{}"}}
            ],
        }
    )
    messages.append(
        {
            "role": "tool",
            "tool_call_id": "call_old",
            "content": ("X" * 1800) + "\n[HOOK_AUDIT] no live Excel formulas",
        }
    )
    # 6 échanges récents (12 messages) devant être conservés intacts
    for i in range(6):
        messages.append(
            {
                "role": "assistant",
                "tool_calls": [
                    {"id": f"call_{i}", "type": "function", "function": {"name": "read_file", "arguments": "{}"}}
                ],
            }
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": f"call_{i}",
                "content": f"ok_{i}",
            }
        )

    # Cas 1 : passe 1 seule suffit si keep_recent=12 garde la récence intacte
    compacted = _compact_messages(
        messages, max_chars=2400, keep_recent=12, older_tool_limit=120
    )
    assert compacted[0]["content"] == "SYSTEM_PROMPT"
    assert compacted[1]["content"] == "USER_INSTRUCTION"
    assert _estimate_messages_chars(compacted) <= 2400
    assert any("[HOOK_AUDIT] no live Excel formulas" in str(m.get("content", "")) for m in compacted)
    assert compacted[-1]["content"] == "ok_5"
    # Vérifier qu'aucun message tool orphelin ne précède un assistant(tool_calls)
    for idx in range(2, len(compacted)):
        if compacted[idx].get("role") == "tool":
            prev = compacted[idx - 1]
            assert prev.get("role") in ("assistant", "tool")

    # Cas 2 : passe 2 supprime les groupes complets les plus anciens et insère [CONTEXT_COMPACTED]
    tight = _compact_messages(
        messages, max_chars=500, keep_recent=4, older_tool_limit=80
    )
    assert tight[0]["content"] == "SYSTEM_PROMPT"
    assert tight[1]["content"] == "USER_INSTRUCTION"
    assert "[CONTEXT_COMPACTED]" in str(tight[2].get("content", ""))
    assert tight[3].get("role") != "tool"
    assert tight[-1]["content"] == "ok_5"


def test_completion_retries_once_on_context_length_error() -> None:
    """
    @definition : vérifie la compaction agressive et la relance unique sur erreur context length
    @args/params : aucun
    @return : None
    """
    from harness import _create_completion_with_compaction, _estimate_messages_chars

    class ContextOverflowOnceClient:
        def __init__(self) -> None:
            self.calls = 0
            self.seen_sizes: List[int] = []
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            msgs = kwargs["messages"]
            self.seen_sizes.append(_estimate_messages_chars(msgs))
            if self.calls == 1:
                raise RuntimeError(
                    "Error code: 400 - the prompt is longer than the context length currently available"
                )
            return SimpleNamespace(
                choices=[SimpleNamespace(message=ScriptedMessage(content="recovered"), finish_reason="stop")],
                usage=None,
            )

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "USR"},
    ]
    for i in range(10):
        messages.append(
            {
                "role": "assistant",
                "tool_calls": [
                    {"id": f"c_{i}", "type": "function", "function": {"name": "execute_python_code", "arguments": "{}"}}
                ],
            }
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": f"c_{i}",
                "content": f"R{i}_" + ("Z" * 500),
            }
        )

    client = ContextOverflowOnceClient()
    resp = asyncio.run(
        _create_completion_with_compaction(
            client,
            messages,
            max_chars=5000,
            model="gemma4:26b",
        )
    )
    assert client.calls == 2
    assert client.seen_sizes[1] < client.seen_sizes[0]
    assert resp.choices[0].message.content == "recovered"


def test_completion_retries_on_transient_503_error(monkeypatch: Any) -> None:
    """
    @definition : vérifie le retry automatique avec backoff sur erreur transitoire 503 UNAVAILABLE
    @args/params : monkeypatch - fixture pytest pour court-circuiter asyncio.sleep
    @return : None
    """
    import harness as harness_mod
    from harness import _create_completion_with_compaction

    sleeps: List[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(harness_mod.asyncio, "sleep", fake_sleep)

    class Transient503Client:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            if self.calls <= 2:
                raise RuntimeError("Error code: 503 - UNAVAILABLE high demand")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=ScriptedMessage(content="ok_after_503"), finish_reason="stop")],
                usage=None,
            )

    client = Transient503Client()
    messages = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USR"}]
    resp = asyncio.run(_create_completion_with_compaction(client, messages, model="gemini-3.8-flash"))
    assert client.calls == 3
    assert sleeps == [2.0, 5.0]
    assert resp.choices[0].message.content == "ok_after_503"


def test_completion_retries_on_429_rate_limit_with_retry_delay(monkeypatch: Any) -> None:
    """
    @definition : vérifie le retry automatique sur 429 RESOURCE_EXHAUSTED avec parsing du délai
    @args/params : monkeypatch - fixture pytest pour court-circuiter asyncio.sleep
    @return : None
    """
    import harness as harness_mod
    from harness import _create_completion_with_compaction

    sleeps: List[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    monkeypatch.setattr(harness_mod.asyncio, "sleep", fake_sleep)

    class RateLimitOnceClient:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("Error code: 429 - RESOURCE_EXHAUSTED. Please retry in 45.5s.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=ScriptedMessage(content="ok_after_429"), finish_reason="stop")],
                usage=None,
            )

    client = RateLimitOnceClient()
    messages = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USR"}]
    resp = asyncio.run(_create_completion_with_compaction(client, messages, model="gemini-3.8-flash"))
    assert client.calls == 2
    assert sleeps == [47.5]
    assert resp.choices[0].message.content == "ok_after_429"


def test_mep_routing_ifc_routes_to_mechanical_despite_civil_ifc_terms() -> None:
    """
    @definition : vérifie qu'une tâche MEP IFC route vers mechanical même si model.ifc/IfcSite sont cités
    @args/params : aucun
    @return : None
    """
    detected = detect_engineering_discipline(
        instruction=(
            "Coordinate overhead cable tray, power busway, and chilled water routing "
            "serving racks and CRAH units with sprinkler clearance; output/solution.py -> model.ifc."
        ),
        file_paths=["input/A-101.png", "input/M-101.png", "output/solution.py"],
        exploration_summary="DISCIPLINE: civil\nIfcSite and model.ifc hierarchy planned.",
    )
    assert detected == "mechanical"


def test_inspect_image_and_multimodal_compaction(tmp_path: Path) -> None:
    """
    @definition : vérifie inspect_image, la redirection read_file/*.png et la compaction des anciennes images
    @args/params : tmp_path (Path) - répertoire temporaire pytest
    @return : None
    """
    import pymupdf
    from src.tools import inspect_image, read_workspace_file
    from harness import _compact_messages, _build_multimodal_user_message

    img_path = tmp_path / "plan.png"
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 2000, 1000), False)
    pix.clear_with(255)
    pix.save(str(img_path))

    # 1. Redimensionnement et encodage base64 via inspect_image et read_workspace_file
    payload = inspect_image(str(img_path), max_side_px=1600)
    assert payload["__ple_image__"] is True
    assert payload["orig_width"] == 2000
    assert payload["orig_height"] == 1000
    assert payload["width"] == 1600
    assert payload["height"] == 800
    assert len(payload["base64_png"]) > 100

    redirected = read_workspace_file(str(img_path))
    assert isinstance(redirected, dict)
    assert redirected["__ple_image__"] is True

    # 2. Injection image_url sans base64 dans role=tool lors d'un appel run_bi_model_agent
    class MultimodalMockClient:
        def __init__(self) -> None:
            self.calls = 0
            self.recorded_messages: List[Any] = []
            self.chat = SimpleNamespace(
                completions=SimpleNamespace(create=self.create)
            )

        async def create(self, **kwargs: Any) -> Any:
            self.recorded_messages.append(json.loads(json.dumps(kwargs["messages"])))
            idx = self.calls
            self.calls += 1
            if idx == 0:
                msg = ScriptedMessage(
                    call={
                        "id": "p1_img",
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "arguments": json.dumps({"path": "plan.png"}),
                        },
                    },
                    content=None,
                )
            elif idx == 1:
                msg = ScriptedMessage(content="DISCIPLINE: mechanical\nPlan lu.")
            elif idx == 2:
                msg = ScriptedMessage(
                    call={
                        "id": "p2_write",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {
                                    "path": "result.json",
                                    "content": json.dumps({"ok": True}),
                                }
                            ),
                        },
                    },
                    content=None,
                )
            else:
                msg = ScriptedMessage(content="Terminé.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    client = MultimodalMockClient()
    res = asyncio.run(
        run_bi_model_agent(
            session=SyntheticSession(tmp_path, "Inspect plan.png and write result.json."),
            client=client,
            max_calls=20,
        )
    )
    assert res["phase1_calls"] == 2
    second_p1_msgs = client.recorded_messages[1]
    tool_msgs = [m for m in second_p1_msgs if m.get("role") == "tool"]
    assert tool_msgs and "data:image/png;base64" not in str(tool_msgs[0]["content"])
    multimodal_msgs = [
        m for m in second_p1_msgs if m.get("role") == "user" and isinstance(m.get("content"), list)
    ]
    assert len(multimodal_msgs) == 1
    assert any(
        isinstance(part, dict)
        and part.get("type") == "image_url"
        and str(part.get("image_url", {}).get("url", "")).startswith("data:image/png;base64,")
        for part in multimodal_msgs[0]["content"]
    )

    # 3. Compaction des anciennes images au-delà de max_active_images=3
    hist: List[Dict[str, Any]] = [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "USR"},
    ]
    for i in range(4):
        sample = dict(payload)
        sample["file_name"] = f"img_{i}.png"
        hist.append(_build_multimodal_user_message([sample]))

    compacted = _compact_messages(hist, max_chars=65000, max_active_images=3)
    active_urls = [
        part
        for m in compacted
        if isinstance(m.get("content"), list)
        for part in m["content"]
        if isinstance(part, dict) and part.get("type") == "image_url"
    ]
    placeholders = [
        part
        for m in compacted
        if isinstance(m.get("content"), list)
        for part in m["content"]
        if isinstance(part, dict) and part.get("text") == "[image précédente compactée]"
    ]
    assert len(active_urls) == 3
    assert len(placeholders) == 1


def test_phase1_preloads_png_drawings_on_image_only_workspace(tmp_path: Path) -> None:
    """
    @definition : Vérifie le préchargement automatique de A-101/A-301 en Phase 1 sur un workspace image-only.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    from PIL import Image
    from harness import _select_preload_images, run_bi_model_agent
    from src.working_memory import WorkingMemory

    # 1. Sélection : ignorer si PDF présent, sinon prioriser A-101 puis A-301 et exclure debug/summary
    assert _select_preload_images(["input/A-101.png", "spec.pdf"]) == []
    selected = _select_preload_images(
        [
            "debug_view.png",
            "summary_A-101.png.png",
            "input/E-101.png",
            "input/A-301.png",
            "input/A-101.png",
        ]
    )
    assert selected == ["input/A-101.png", "input/A-301.png"]

    # 2. Intégration dans run_bi_model_agent : p1_messages[1] multimodal + WorkingMemory renseignée
    in_dir = tmp_path / "input"
    in_dir.mkdir(parents=True)
    for name, color in (
        ("A-101.png", (20, 90, 180)),
        ("A-301.png", (180, 90, 20)),
        ("E-101.png", (40, 150, 60)),
    ):
        Image.new("RGB", (64, 64), color=color).save(in_dir / name)

    class PreloadSpyClient:
        def __init__(self) -> None:
            self.recorded_messages: List[List[Dict[str, Any]]] = []
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        async def create(self, **kwargs: Any) -> Any:
            self.recorded_messages.append(json.loads(json.dumps(kwargs["messages"])))
            idx = self.calls
            self.calls += 1
            if idx == 0:
                msg = ScriptedMessage(content="DISCIPLINE: mechanical\nPlans A-101 et A-301 extraits.")
            elif idx == 1:
                msg = ScriptedMessage(
                    call={
                        "id": "p2_write",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {
                                    "path": "result.json",
                                    "content": json.dumps({"ok": True}),
                                }
                            ),
                        },
                    },
                    content=None,
                )
            else:
                msg = ScriptedMessage(content="Terminé.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    client = PreloadSpyClient()
    res = asyncio.run(
        run_bi_model_agent(
            session=SyntheticSession(tmp_path, "Route MEP in data hall."),
            client=client,
            max_calls=20,
        )
    )
    assert res["phase1_calls"] == 1
    p1_first_call = client.recorded_messages[0]
    assert [m["role"] for m in p1_first_call] == ["system", "user"]
    user_parts = p1_first_call[1]["content"]
    assert isinstance(user_parts, list)
    img_parts = [p for p in user_parts if isinstance(p, dict) and p.get("type") == "image_url"]
    assert len(img_parts) == 2
    assert "input/E-101.png" in str(user_parts[0].get("text", ""))

    mem = WorkingMemory(tmp_path)
    mem.load()
    assert mem.data["inspected_files"] == ["input/A-101.png", "input/A-301.png"]


def test_deliverable_gate_prompt_requires_tool_call(tmp_path: Path) -> None:
    """
    @definition : Vérifie que la gate livrable exige un appel d'outil (pas une réponse texte seule).
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    from src.ple_hybrid_harness import (
        DeliverablePackager,
        HardConstraintGateVerifier,
        build_default_hooks,
    )

    packager = DeliverablePackager(tmp_path, initial_files=set())
    verifier = HardConstraintGateVerifier(tmp_path / ".ple_scratch")
    hooks = build_default_hooks(packager, verifier, tmp_path / ".ple_scratch")
    blockers = hooks.run_pre_finish()
    assert len(blockers) == 1
    assert blockers[0]["action"] == "deliverable_gate"
    prompt = blockers[0]["prompt"]
    assert "write_file" in prompt and "execute_python_code" in prompt
    assert "texte seul" in prompt.lower()


def test_gpu_pilot_fails_fast_when_task_dir_missing(tmp_path: Path) -> None:
    """
    @definition : Vérifie que _load_task_context lève FileNotFoundError immédiatement si la tâche est absente.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    from scripts.run_kaggle_gpu_gemma4 import _load_task_context

    with pytest.raises(FileNotFoundError, match="Cell 4"):
        _load_task_context(tmp_path / "missing-task")

    task_dir = tmp_path / "valid-task"
    sub_ws = task_dir / "environment" / "filesystem" / "sub_ws"
    sub_ws.mkdir(parents=True)
    instruction_text = "Route overhead MEP services cleanly."
    (task_dir / "instruction.md").write_text(instruction_text, encoding="utf-8")

    workdir, instruction = _load_task_context(task_dir)
    assert workdir == sub_ws
    assert instruction == instruction_text


def test_create_completion_fails_fast_on_daily_quota_429(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    @definition : Vérifie l'absence de retry/sleep sur un 429 de quota journalier (PerDay / retryDelay > 300 s).
    @args/params : monkeypatch (pytest.MonkeyPatch) - fixture pytest pour neutraliser asyncio.sleep.
    @return : None.
    """
    import harness as h_mod

    assert h_mod._is_daily_quota_error("429 resource_exhausted. please retry in 12.5s.") is False
    assert (
        h_mod._is_daily_quota_error(
            "429 quotaMetric: generativelanguage.googleapis.com/generate_content_free_tier_requests "
            "quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier "
            "Please retry in 8.2s. retryDelay: '8s'"
        )
        is False
    )
    assert h_mod._is_daily_quota_error("429 quota {'retryDelay': '600s'}") is True

    async def _fail_if_slept(_delay: float) -> None:
        raise AssertionError("asyncio.sleep must not be called on daily quota 429")

    monkeypatch.setattr(h_mod.asyncio, "sleep", _fail_if_slept)

    class DailyQuotaClient:
        def __init__(self) -> None:
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        async def create(self, **_kwargs: Any) -> Any:
            self.calls += 1
            raise RuntimeError(
                "Error code: 429 - GenerateRequestsPerDayPerProjectPerModel-FreeTier. "
                "Please retry in 14h47m29s. retryDelay: '53249s'"
            )

    client = DailyQuotaClient()
    with pytest.raises(RuntimeError, match="GenerateRequestsPerDayPerProjectPerModel"):
        asyncio.run(
            h_mod._create_completion_with_compaction(
                client,
                [{"role": "system", "content": "S"}, {"role": "user", "content": "U"}],
                model="gemini-3.8-flash",
            )
        )
    assert client.calls == 1


def test_phase1_and_phase2_preload_ifc_contract_md(tmp_path: Path) -> None:
    """
    @definition : Vérifie le préchargement automatique de docs/ifc_contract.md en Phase 1 et Phase 2.
    @args/params : tmp_path (Path) - dossier temporaire pytest.
    @return : None.
    """
    from harness import run_bi_model_agent
    from src.working_memory import WorkingMemory

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir(parents=True)
    contract_text = "Use METRE and DCD_Layout.LayoutId on every IfcBuilding."
    (docs_dir / "ifc_contract.md").write_text(contract_text, encoding="utf-8")

    class ContractSpyClient:
        def __init__(self) -> None:
            self.recorded_messages: List[List[Dict[str, Any]]] = []
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

        async def create(self, **kwargs: Any) -> Any:
            self.recorded_messages.append(json.loads(json.dumps(kwargs["messages"])))
            idx = self.calls
            self.calls += 1
            if idx == 0:
                msg = ScriptedMessage(content="DISCIPLINE: civil\nContrat lu.")
            elif idx == 1:
                msg = ScriptedMessage(
                    call={
                        "id": "p2_write",
                        "type": "function",
                        "function": {
                            "name": "write_file",
                            "arguments": json.dumps(
                                {
                                    "path": "result.json",
                                    "content": json.dumps({"ok": True}),
                                }
                            ),
                        },
                    },
                    content=None,
                )
            else:
                msg = ScriptedMessage(content="Terminé.")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=msg, finish_reason="stop")],
                usage=None,
            )

    client = ContractSpyClient()
    res = asyncio.run(
        run_bi_model_agent(
            session=SyntheticSession(tmp_path, "Build site model IFC."),
            client=client,
            max_calls=20,
        )
    )
    assert res["phase1_calls"] == 1
    p1_user = str(client.recorded_messages[0][1]["content"])
    p2_user = str(client.recorded_messages[1][1]["content"])
    assert "[CONTRAT IFC PRÉCHARGÉ : docs/ifc_contract.md]" in p1_user
    assert "DCD_Layout.LayoutId" in p1_user
    assert "[CONTRAT IFC PRÉCHARGÉ : docs/ifc_contract.md]" in p2_user
    assert "DCD_Layout.LayoutId" in p2_user

    mem = WorkingMemory(tmp_path)
    mem.load()
    assert "docs/ifc_contract.md" in mem.data["inspected_files"]
