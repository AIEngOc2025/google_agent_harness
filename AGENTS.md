# AGENTS.md — Règles de la compétition PLE & conventions d'implémentation

Ce fichier consigne les règles officielles de la compétition **Google – Agent Harness on Physical-Engineering's Last Exam (PLE)** ainsi que les règles techniques à respecter pour toute implémentation future dans ce dépôt et sur Kaggle.

---

## 1. Règles officielles de la compétition PLE

### 1.1 Modèle unique imposé via proxy (`submission.yaml`)
- **Un seul modèle par soumission** : les flux multi-agents / multi-phases (ex. Phase 1 Exploration + Phase 2 Optimisation) doivent impérativement utiliser **le même modèle** configuré dans `submission.yaml` (`model_api: google-cloud/<id>` parmi les 8 modèles officiels).
- **Proxy d'évaluation** : toutes les requêtes passent par le proxy officiel (`MODEL_BASE_URL` / `OPENAI_BASE_URL`). Les clés API externes, serveurs privés et accès Internet (`network_mode = "no-network"`) sont bloqués.

### 1.2 Protocole d'évaluation & anti-fuite
- **Pas de *grader-in-the-loop* en évaluation officielle** : lors des runs revendiqués comme conformes au protocole PLE, le solveur ne doit **jamais** exécuter le grader officiel ni recevoir ses diagnostics avant `finish` (`GRADER_ACCEPTANCE_GATE` désactivé). Le grader note uniquement après la clôture.
- **Contrôles locaux indépendants autorisés** : les gardes déterministes dérivés des exigences explicites de l'énoncé (ex. `ROAD_CLEARANCE_GATE`, validation de schéma IFC4, équilibre statique, absence de `NaN`/`Inf` dans les CSV) sont autorisés avant `finish`.
- **Aucune fuite du jeu privé** : ne jamais régler le harnais sur les 56 tâches cachées du leaderboard ; utiliser uniquement les 29 tâches publiques du dev set (`eval/dev_set.yaml`).
- **Confidentialité du dataset** : les fichiers de `google/physical-engineerings-last-exam` ne doivent jamais être redistribués publiquement (ni commités dans Git, ni publiés dans un notebook public).

### 1.3 Contraintes d'exécution & livrables de soumission
- **Structure du dépôt** : racine contenant `submission.yaml`, `serve.py`, `harness.py`, licence open source (`MIT` ou `Apache-2.0`) et le dossier décompressé `artifacts/`.
- **Poids & environnement** : soumission `< 1 GiB` (éviter les dépendances lourdes type `torch` / poids de vision téléchargés au runtime) ; exécution hors-ligne dans des conteneurs limités (ex. `2 CPU / 4 Go RAM`, budget max `6 h` = `21 600 s`).
- **Writeup Kaggle (Étape 1)** : `2 000` mots maximum avec 3 graphiques obligatoires (diagramme d'architecture, courbe score/coût en tokens, analyse des échecs sur le dev set).

---

## 2. Règles d'architecture & de budget (implémentations futures)

### 2.1 Architecture multi-phase mono-modèle
- Conserver la séparation des rôles (Phase 1 : inventaire, extraction ciblée via `extract_pdf_cascade`, détection de discipline ; Phase 2 : modélisation physique, optimisation `scipy` / `ifcopenshell`, audit déterministe et injection unique de la skill de discipline), **mais en routant les deux phases sur le même modèle officiel**.
- **Plafonnement `max_output_tokens`** : fixer explicitement `max_tokens` / `max_output_tokens` (ex. `8192` ou `16384`) dans les appels modèle pour éviter les réservations de quota excessives (~`1,35 $`/appel sur Kaggle) et les erreurs `403 PermissionDeniedError`.

### 2.2 Protocole A/B & comparabilité
- Toujours garder `Baseline_Google` strictement inchangé et isolé (sessions/workspaces séparés, aucune lecture croisée).
- Conserver des budgets identiques entre variantes (ex. `max_calls=150`, `budget_sec=3000` sur le pilote Kaggle) et viser au moins **3 runs appariés** par variante pour absorber la variance inter-runs.

---

## 3. Conventions de code du dépôt
- **Gestionnaire Python** : `uv` (`/Users/mpaga/.local/bin/uv`), commandes lancées via `uv run`, dépendances installées dans le `.venv` du projet après vérification de compatibilité.
- **Qualité & style** : PEP 8 / PyEPL, docstrings `@definition`, `@args/params`, `@return` sur toutes les fonctions, et commentaires `#` explicatifs.
- **Tests** : valider toute modification par `uv run pytest tests/ -q`.
