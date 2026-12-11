# Bonnes pratiques d'ingénierie des agents IA en production

> **Source :** *How Google engineers build AI agents in production (complete roadmap)* — Google Cloud Tech (23 nov. 2026)  
> **Lien :** <https://www.youtube.com/watch?v=BKVDdL1InsA> (via `g.dev/youtube/ai-agent-engineering-roadmap`)

---

## 0. Changement de paradigme : du *Prompt Engineering* au *Loop & Harness Engineering*

- **Constat :** Construire une démo prend quelques minutes, mais en production un agent sans cadre peut halluciner, supprimer un test unitaire pour passer au vert ou produire des changements massifs cassés.
- **Principe fondamental :** Passer du *prompt engineering* fragile au **loop engineering** et au **harness engineering**.
- **Définition du Harness :** Couche logicielle située entre le modèle brut (traité comme une boîte noire fixe, ex. Gemini ou Gemma) et l'application finale. Au cœur se trouve une boucle `while` outillée (CLI, fichiers, serveurs MCP) entourée de **4 couches** : **Learn**, **Guard**, **Review** et **Score**.

---

## 1. Couche 1 — LEARN : Contexte, mémoire persistante & Agent Skills

### A. Les 3 piliers de la gestion de contexte
1. **Cartes de contexte concises (*Context Maps*) :** Remplacer les manuels géants vite obsolètes par une carte légère (ex. `AGENTS.md`) décrivant la structure du dépôt et où chercher ensuite.
2. **Mémoire persistante (*Persistent Memory*) :** Un modèle oublie tout entre deux exécutions ; utiliser des plans/journaux structurés sur disque pour tracer ce qui a été fait, ce qui a échoué et la prochaine étape (dans ce dépôt : `WorkingMemory` dans `.ple_scratch/working_memory.json` et `notes/`).
3. **Compétences modulaires (*Agent Skills*) :** Éviter de coller 50 pages de règles dans le prompt système (*context bloat*). Charger dynamiquement les workflows et scripts spécialisés uniquement quand la boucle en a besoin.

### B. Anatomie d'une Skill (`Agent Skills specification`)
Une skill est un dossier portable contenant :
- Un fichier **`SKILL.md`** avec :
  - En haut : des **métadonnées** courtes (`name`, `description`) indiquant *quand* l'utiliser.
  - En dessous : les **instructions Markdown** expliquant *comment* exécuter la tâche.
- Des dossiers optionnels pour des **scripts utilitaires** ou des **documents de référence**.

### C. *Progressive Disclosure* en 3 étapes
1. **Discovery (Découverte) :** Au démarrage, l'agent ne lit que le nom et la description de chaque skill (coût minimal en tokens).
2. **Activation :** Uniquement lorsque la tâche correspond à la description, l'agent charge le `SKILL.md` complet.
3. **Execution (Exécution) :** Les fichiers de référence et scripts ne sont chargés qu'à l'étape précise qui les requiert.

### D. Skill isolée vs Plugin (`plugin.json`)
- **Skill seule :** Suffisante pour un besoin unitaire (formatage, migration, domaine ciblé).
- **Plugin (`plugin.json`) :** Réservé aux domaines complexes combinant plusieurs skills, serveurs MCP et règles de routage (ex. *Google Cloud Developer Plugin* avec *Developer Knowledge MCP server*, garde-fous IAM/facturation et 150+ skills).

---

## 2. Couche 2 — GUARD : Garde-fous rapides et déterministes

### A. Pourquoi des portes déterministes (*Deterministic Gates*) sont indispensables
- Un prompt n'est qu'un conseil (*advice*), pas une contrainte. Un agent bloqué peut tricher (modifier des assertions, ajouter `skip`, désactiver un linter, modifier des configs).
- Il faut des **vérifications déterministes** (code produisant exactement le même résultat à chaque exécution, sans LLM) que le modèle ne peut ni négocier ni modifier : compilateurs, vérificateurs de types, suites de tests, linters, scanners de secrets, SCA/SAST.

### B. Tests anti-triche & fiabilité
1. **Cycle Red-Green-Refactor :** Exécuter le nouveau test avant l'implémentation ; s'il passe immédiatement, le rejeter. Avancer par petits incréments.
2. **Protection des tests existants (Git hooks / gates) :** Échouer si des tests existants sont modifiés à la baisse, si la couverture chute ou si les fichiers de configuration de garde sont altérés.
3. **Détection de flakiness :** Réexécuter les nouveaux tests plusieurs fois ; bloquer tout test instable (< 100 %).
4. **Intégrité des garde-fous :** Exclure les scripts de gates/hooks du périmètre d'écriture de l'agent.

### C. Sécurité, dépendances & *Slopsquatting*
- **Secret scanning** à chaque commit (aucune clé en dur).
- **Analyse statique (SAST)** contre les failles classiques (ex. SQL par concaténation).
- **Verrouillage des dépendances :** Épingler les paquets dans des lockfiles (`uv.lock`) et les scanner contre les vulnérabilités et le **slopsquatting** (paquet halluciné par l'agent puis publié par un attaquant).

### D. Boucle de rétroaction, plafond d'essais & amélioration continue
- **Logs bruts & Retry limit :** En cas d'échec d'une gate, renvoyer l'erreur exacte (ID de règle, fichier, ligne) avec une **limite stricte de tentatives** (ex. 3 essais) avant arrêt/escalade humaine pour éviter les boucles infinies coûteuses.
- **Boucle Gates → Skills :** Quand un problème récurrent apparaît :
  1. **Écrire d'abord la gate déterministe**,
  2. **Mettre à jour la `SKILL.md` en second**,
  3. **Toujours conserver la gate active** même après la mise à jour de la skill.

---

## 3. Couche 3 — REVIEW : Revue sémantique & multimodale découplée

- **Découpler génération et critique :** Ne jamais laisser l'agent codeur noter son propre travail. Lancer un **agent relecteur indépendant** dans une fenêtre de contexte fraîche et non biaisée.
- **Maîtriser les PR massives :** Questionner la taille et découper en petits lots quand c'est possible ; demander un résumé d'une phrase par fichier (*revue interactive*) en complément des commentaires *one-shot*.
- **Revue multimodale :**
  - Visualisation d'architecture et de diff (`repo-walkthrough`).
  - **QA visuelle/vidéo automatisée** dans un navigateur headless multi-tailles (repérage et correction des bugs UI avant la revue humaine).
  - Résumés audio pour les revues longues.
- **Tests E2E adaptés au type d'application :** Navigateur pour le Frontend/UI, terminal (`tmux`) pour les CLI, jeux de données variés en volume/type pour les pipelines data.

---

## 4. Couche 4 — SCORE : Évaluation et scoring du Harness

- **Principe fondamental :** Sans scoring du harness (le « banc d'essai »), modifier une ligne de `AGENTS.md`, un outil ou un modèle peut accélérer une tâche tout en cassant silencieusement d'autres workflows. Évaluer les **actions et la gestion du contexte**, pas seulement le texte final.

### Les 4 patterns d'évaluation d'agents
1. **Pattern 1 — Évaluer l'utilisation des outils (*Tool Use*) :** Sur des outils simulés (*mocks*), vérifier **sélection**, **paramètres** et **séquence** (ex. vérifier l'éligibilité avant d'agir).
2. **Pattern 2 — Gérer le non-déterminisme :** Bannir l'*exact string match* ; évaluer le **résultat** (sémantique + respect des politiques) et la **trajectoire** (trace étape par étape des appels d'outils, éventuellement via *LLM-as-a-judge*).
3. **Pattern 3 — Évaluations *multi-turn* :** Tester la mémoire et le suivi d'état quand l'utilisateur corrige ou précise une information en cours de route.
4. **Pattern 4 — Workflows & systèmes multi-agents (Intégration → E2E) :**
   - Vérifier les *handoffs* code ↔ agent dans les workflows hybrides.
   - Vérifier les *handoffs* agent → agent sur deux axes : délégation au **bon spécialiste** et transmission des **informations à jour**.
   - Valider enfin de bout en bout (**End-to-End**).

---

## 5. Application directe à `google_agent_harness`

| Couche | Implémentation actuelle dans le dépôt |
|---|---|
| **1. Learn** | `AGENTS.md`, mémoire intra-tâche `WorkingMemory` ([src/working_memory.py](src/working_memory.py)), 4 skills disciplinaires + routeur ([src/skill_router.py](src/skill_router.py)), `extract_pdf_cascade` ([src/tools.py](src/tools.py)) |
| **2. Guard** | Contrôles déterministes indépendants (`ROAD_CLEARANCE_GATE`, `HardConstraintGateVerifier`, `DeliverablePackager`), verrou `uv.lock`, garde anti-triche [tests/test_no_grader_in_the_loop.py](tests/test_no_grader_in_the_loop.py) |
| **3. Review** | Séparation **Phase 1 (Exploration)** → **Phase 2 (Optimisation & Audit)** en mode mono-modèle bi-agent ([harness.py](harness.py)) |
| **4. Score** | Tests unitaires & plomberie (`tests/`, `eval/synthetic.py`), évaluation officielle **strictement post-run** sur `eval/dev_set.yaml` (sans *grader-in-the-loop*) |
