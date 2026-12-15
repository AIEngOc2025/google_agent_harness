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
