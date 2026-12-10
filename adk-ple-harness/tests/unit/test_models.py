"""Tests unitaires pour la normalisation et la construction des modèles PLE."""

from __future__ import annotations

import pytest
from google.adk.models.lite_llm import LiteLlm

from app.agent import build_model, normalize_model_name


def test_normalize_model_name_strips_prefixes_and_handles_empty() -> None:
    """
    @definition : vérifie le retrait des préfixes google-cloud/ et google/ et le repli par défaut
    @args/params : aucun
    @return : None
    """
    assert normalize_model_name("google-cloud/gemini-3.8-flash") == "gemini-3.8-flash"
    assert normalize_model_name("google/gemini-3.8-flash") == "gemini-3.8-flash"
    assert normalize_model_name("gemma-4-26b") == "gemma-4-26b"
    assert normalize_model_name(None) == "gemini-3.8-flash"
    assert normalize_model_name("   ") == "gemini-3.8-flash"


def test_build_model_normalizes_for_litellm_openai_endpoint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    @definition : vérifie que build_model configure LiteLlm avec openai/gemini-3.8-flash sans double préfixe
    @args/params : monkeypatch (pytest.MonkeyPatch) gestionnaire d'environnement de test
    @return : None
    """
    monkeypatch.setenv("MODEL_BASE_URL", "http://127.0.0.1:4000/v1")
    monkeypatch.setenv("MODEL_API_KEY", "test-key")
    monkeypatch.setenv("MODEL_NAME", "google-cloud/gemini-3.8-flash")

    model = build_model()
    assert isinstance(model, LiteLlm)
    assert model.model == "openai/gemini-3.8-flash"
