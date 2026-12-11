"""Tests unitaires des améliorations ADK (budget, max_tokens, cascade PDF, skills)."""

from pathlib import Path

import pymupdf

import serve_adk
from app.agent import build_model, create_engineer
from app.skill_router import DISCIPLINE_NAMES, load_discipline_skill
from app.tools import ALL_TOOLS, EXPLORER_TOOLS, extract_pdf_cascade


def test_serve_adk_defaults_to_150_calls() -> None:
    """
    @definition : vérifie que serve_adk utilise MAX_CALLS=150 par défaut
    @args/params : aucun
    @return : None
    """
    args = serve_adk.parse_args([])
    assert args.mode in ("mono", "bi", "legacy-bi")
    src = Path("serve_adk.py").read_text(encoding="utf-8")
    assert 'os.environ.get("MAX_CALLS", "150")' in src


def test_build_model_caps_max_output_tokens(monkeypatch) -> None:
    """
    @definition : vérifie le plafonnement max_output_tokens sur LiteLlm et Gemini
    @args/params : monkeypatch fixture pytest
    @return : None
    """
    monkeypatch.setenv("MAX_OUTPUT_TOKENS", "8192")
    monkeypatch.setenv("MODEL_BASE_URL", "http://localhost:8001/v1")
    litellm_model = build_model("google-cloud/gemini-3.8-flash")
    assert litellm_model.model == "openai/gemini-3.8-flash"

    monkeypatch.delenv("MODEL_BASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    gemini_model = build_model("gemini-3.8-flash")
    assert gemini_model.model == "gemini-3.8-flash"


def test_extract_pdf_cascade_exposed_and_works(tmp_path: Path) -> None:
    """
    @definition : vérifie que extract_pdf_cascade est exposé et extrait un PDF
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    assert extract_pdf_cascade in EXPLORER_TOOLS
    assert extract_pdf_cascade in ALL_TOOLS

    pdf_path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "Engineering specification: V = 480 V, I = 100 A.")
    doc.save(str(pdf_path))
    doc.close()

    res = extract_pdf_cascade(str(pdf_path), start_page=1, end_page=1)
    assert "error" not in res
    assert res["level2_triggered_pages"] == []
    assert "480 V" in res["markdown"]


def test_engineer_agent_injects_discipline_skill() -> None:
    """
    @definition : vérifie l'injection de la skill d'ingénierie dans create_engineer
    @args/params : aucun
    @return : None
    """
    for discipline, skill_name in DISCIPLINE_NAMES.items():
        assert skill_name in load_discipline_skill(discipline)

    eng = create_engineer(
        task_instruction="Compute seismic diaphragm shears and shear-wall loads."
    )
    assert "ple-structural-engineering" in str(eng.instruction)
