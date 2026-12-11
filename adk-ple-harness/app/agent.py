# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Définition des agents ADK (mono-agent et bi-agent Workflow) pour PLE."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from google.adk.agents import Agent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.models.lite_llm import LiteLlm
from google.adk.workflow import Workflow
from google.genai import types

from app.skill_router import build_phase2_system_prompt
from app.tools import ALL_TOOLS, EXPLORER_TOOLS

DEFAULT_MODEL = "gemini-3.8-flash"

# Prompt système du mode mono-agent inspiré de src/prompt.py
MONO_INSTRUCTION = """Vous êtes un ingénieur expert multi-disciplinaire \
(Génie Civil, Mécanique, Électrique, Structure).
Votre mission est de résoudre des tâches d'ingénierie physique complexes \
en exploitant les fichiers du workspace et en produisant des livrables exacts.

Outils disponibles :
1. list_workspace_files(max_depth) : cartographie les fichiers visibles du projet.
2. read_workspace_file(path, start_line, end_line) : lit un fichier texte ciblé.
3. write_workspace_file(path, content) : rédige un livrable ou un script.
4. execute_command(command, timeout_sec) : exécute une commande bash ou Python \
(calculs déterministes, inspection PDF/XLSX/IFC).
5. extract_pdf_cascade(file_path, start_page, end_page) : cascade PDF à 2 \
niveaux (texte + tableaux Markdown via PyMuPDF/pdfplumber, fallback ciblé \
Docling/PNG sur 1-3 pages scannées).

Protocole obligatoire :
- Phase 1 (Inspection) : lister les fichiers et ignorer les distracteurs \
(old, draft, obsolete, archive, superseded, cancelled).
- Phase 2 (Extraction) : lire les consignes et extraire les paramètres clés \
sans saturer le contexte (utiliser Python pour PDF/Excel/IFC).
- Phase 3 (Calculs déterministes) : valider toutes les formules, unités et \
contraintes via Python dans execute_command.
- Phase 4 (Livrables & vérification) : écrire les fichiers attendus et vérifier \
leur présence et leur format avant de conclure avec une synthèse précise."""

# Prompt système de l'explorateur (étape 1 du bi-agent)
EXPLORER_INSTRUCTION = """Vous êtes un assistant d'exploration et d'extraction \
pour des tâches d'ingénierie physique.

Consigne de la tâche :
{task_instruction?}

Votre unique mission en Phase 1 est de :
1. Cartographier les fichiers du workspace avec list_workspace_files en \
signalant et en écartant les fichiers distracteurs (old, draft, obsolete, \
archive, superseded, cancelled).
2. Lire les instructions principales et extraire les paramètres numériques, \
tables, contraintes strictes et chemins exacts des livrables attendus \
(via read_workspace_file, extract_pdf_cascade pour les PDF/tableaux, ou un \
script Python en lecture seule dans execute_command pour Excel/IFC).
3. Produire une synthèse structurée et concise indiquant :
   - DISCIPLINE: <civil|electrical|mechanical|structural>
   - Chemins des fichiers sources valides vs distracteurs
   - Paramètres, unités et contraintes strictes
   - Chemins et formats exacts des livrables attendus

Ne créez PAS les livrables finaux dans cette phase."""

# Prompt système de l'ingénieur (étape 2 du bi-agent)
ENGINEER_INSTRUCTION = """Vous êtes un ingénieur expert en modélisation \
physique et optimisation numérique (scipy, numpy, pandas, ifcopenshell, shapely).

Consigne de la tâche :
{task_instruction?}

Synthèse de l'explorateur :
{exploration_summary?}

Votre mission en Phase 2 est de :
1. Formuler rigoureusement le problème physique, les unités et les contraintes.
2. Écrire et exécuter un script Python déterministe via execute_command pour \
calculer/optimiser la solution et générer les livrables exacts demandés \
(ou les écrire via write_workspace_file).
3. Vérifier par commande ou lecture que chaque livrable attendu existe, est \
non vide et respecte toutes les contraintes avant de retourner votre résumé final."""


def normalize_model_name(name: str | None) -> str:
    """
    @definition : normalise un nom de modèle en retirant les préfixes google-cloud/ ou google/
    @args/params : name (str | None) nom brut du modèle
    @return : str identifiant nu du modèle ou DEFAULT_MODEL si vide
    """
    if not isinstance(name, str) or not name.strip():
        return DEFAULT_MODEL
    cleaned = name.strip()
    for prefix in ("google-cloud/", "google/"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    return cleaned or DEFAULT_MODEL


def build_model(
    model_name: str | None = None,
    model_factory: Callable[[str | None], Any] | None = None,
) -> Any:
    """
    @definition : construit le modèle ADK (LiteLlm OpenAI-compatible ou Gemini natif)
    @args/params : model_name (str | None) identifiant du modèle, model_factory (Callable | None) fabrique injectée pour les tests
    @return : Any instance de modèle compatible ADK (BaseLlm, LiteLlm ou Gemini)
    """
    resolved_name = normalize_model_name(model_name or os.environ.get("MODEL_NAME"))
    if model_factory is not None:
        return model_factory(resolved_name)

    base_url = os.environ.get("MODEL_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    api_key = (
        os.environ.get("MODEL_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or "sk-placeholder"
    )
    max_output_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "8192"))
    if base_url:
        # préfixage openai/ requis par LiteLlm pour un endpoint OpenAI-compatible
        litellm_model = (
            resolved_name
            if resolved_name.startswith("openai/")
            else f"openai/{resolved_name}"
        )
        return LiteLlm(
            model=litellm_model,
            api_base=base_url,
            api_key=api_key,
            max_tokens=max_output_tokens,
        )

    # repli sur Gemini natif si aucun proxy OpenAI-compatible n'est configuré
    return Gemini(
        model=resolved_name,
        retry_options=types.HttpRetryOptions(attempts=3),
        generate_content_config=types.GenerateContentConfig(
            max_output_tokens=max_output_tokens,
        ),
    )


def create_mono_agent(
    model_factory: Callable[[str | None], Any] | None = None,
) -> Agent:
    """
    @definition : crée l'agent ADK mono-modèle équipé de tous les outils PLE
    @args/params : model_factory (Callable | None) fabrique de modèle optionnelle pour les tests
    @return : Agent instance configurée pour le mode mono-agent
    """
    model_name = os.environ.get("MODEL_NAME") or DEFAULT_MODEL
    # nom synchronisé avec root_agent_name dans agents-cli-manifest.yaml
    return Agent(
        name="adk_ple_harness",
        model=build_model(model_name, model_factory=model_factory),
        instruction=MONO_INSTRUCTION,
        tools=ALL_TOOLS,
    )


def create_explorer(
    model_factory: Callable[[str | None], Any] | None = None,
) -> Agent:
    """
    @definition : crée le sous-agent explorateur (Phase 1) pour le workflow bi-agent
    @args/params : model_factory (Callable | None) fabrique de modèle optionnelle pour les tests
    @return : Agent instance d'exploration écrivant dans exploration_summary
    """
    exploration_model = (
        os.environ.get("EXPLORATION_MODEL")
        or os.environ.get("MODEL_NAME")
        or DEFAULT_MODEL
    )
    return Agent(
        name="explorer",
        model=build_model(exploration_model, model_factory=model_factory),
        description="Explore le workspace, filtre les distracteurs et extrait les contraintes.",
        instruction=EXPLORER_INSTRUCTION,
        tools=EXPLORER_TOOLS,
        output_key="exploration_summary",
    )


def create_engineer(
    model_factory: Callable[[str | None], Any] | None = None,
    task_instruction: str = "",
    domain_hint: str | None = None,
) -> Agent:
    """
    @definition : crée le sous-agent ingénieur (Phase 2) pour le workflow bi-agent
    @args/params : model_factory, task_instruction (str), domain_hint (str | None)
    @return : Agent instance de résolution et génération des livrables
    """
    # Conformité AGENTS.md : par défaut, la Phase 2 réutilise le même modèle unique
    reasoning_model = (
        os.environ.get("REASONING_MODEL")
        or os.environ.get("MODEL_NAME")
        or DEFAULT_MODEL
    )
    routed = build_phase2_system_prompt(
        base_prompt=ENGINEER_INSTRUCTION,
        instruction=task_instruction,
        domain_hint=domain_hint or os.environ.get("PLE_DOMAIN"),
    )
    return Agent(
        name="engineer",
        model=build_model(reasoning_model, model_factory=model_factory),
        description="Calcule la solution déterministe, génère et vérifie les livrables.",
        instruction=routed["system_prompt"],
        tools=ALL_TOOLS,
    )


def create_bi_workflow(
    model_factory: Callable[[str | None], Any] | None = None,
) -> Workflow:
    """
    @definition : crée le graphe Workflow ADK 2.x en deux étapes (explorateur puis ingénieur)
    @args/params : model_factory (Callable | None) fabrique de modèle optionnelle pour les tests
    @return : Workflow graphe séquentiel START -> explorer -> engineer
    """
    explorer = create_explorer(model_factory=model_factory)
    engineer = create_engineer(model_factory=model_factory)
    # utilisation du graphe Workflow ADK 2.x (SequentialAgent est déprécié)
    return Workflow(
        name="ple_bi",
        edges=[("START", explorer), (explorer, engineer)],
    )


root_agent = create_mono_agent()

app = App(
    root_agent=root_agent,
    name="app",
)
