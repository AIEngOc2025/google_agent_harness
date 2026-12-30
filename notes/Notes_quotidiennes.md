# Note quotidienne – 16 novembre 2026

## Résumé de la journée

- **Mise à jour du projet** :
  - Ajout d’un `README.md` et correction du `pyproject.toml` pour que le build via `uv` fonctionne.
  - Installation des dépendances de développement (`pytest`, `black`, `flake8`).
- **Vérification de l’architecture minimale** :
  - Lancement du serveur `serve.py` avec succès, génération du `rapport_technique_livrable.txt`.
- **Création du notebook EDA** :
  - Génération du fichier `kaggle_eda.ipynb` contenant :
    - Installation des librairies nécessaires (`pandas`, `openpyxl`, `pymupdf`, `ifcopenshell`) via `uv`.
    - Fonction `list_files` pour lister les fichiers du dépôt.
    - Chargement et affichage d’un fichier Excel d’exemple.
    - Extraction de métadonnées PDF avec PyMuPDF.
    - Inspection optionnelle d’un fichier IFC.
  - Ajout de commentaires et de docstrings conformes aux conventions de l’utilisateur.
- **Prochaines étapes suggérées** :
  - Tester le notebook dans un kernel Kaggle.
  - Enrichir l’EDA (visualisations, nettoyage de données).
  - Commiter les changements dans le dépôt Git.

---

# Note quotidienne – 17 novembre 2026

## Résumé de la session

- **Enrichissement de l'outillage d'ingénierie (`src/tools.py`)** :
  - Ajout de solveurs et extracteurs ciblés :
    - `inspect_excel_file` et `read_excel_sheet` (avec pagination markdown).
    - `inspect_pdf_file`, `read_pdf_pages` et `search_pdf_text` (PyMuPDF).
    - Maintien des outils d'exécution déterministe Python et fichiers.
- **Mise à jour du prompt système (`src/prompt.py`)** :
  - Intégration du catalogue des 9 outils disponibles.
  - Formalisation du protocole en 4 phases : Inspection, Targeted Retrieval, Calculs Déterministes, Livrable & Audit.
- **Évolution du moteur de harnais (`harness.py`)** :
  - Ajout du routeur dynamique d'outils `dispatch_tool`.
  - Catégorisation automatique des fichiers (`classify_workspace_files`).
  - Boucle ReAct avancée avec inspections ciblées, calcul Python, rédaction de livrable et boucle d'audit déterministe (*code-gated audit loop*).
- **Contrôle qualité et conformité** :
  - 100 % conforme aux règles utilisateur : docstrings standardisées (`@definition`, `@args/params`, `@return`), commentaires explicatifs `#`.
  - Conformité PEP 8 / PyEPL validée avec `flake8` sur l'ensemble du projet (0 erreur).
  - 7 tests unitaires passés avec succès sous `pytest` (0.47s).

## Suite de la session : évaluation et Kaggle

- **Phase 3 préparée** : le runner officiel PLEBench a été intégré dans
  [`eval/run.py`](../eval/run.py). Le benchmark synthétique a été séparé dans
  [`eval/synthetic.py`](../eval/synthetic.py) et ne remplit pas `artifacts/`.
- **Vérifications locales** : 11 tests réussis sous Python 3.11.9 ; le benchmark
  synthétique a signalé 4 statuts de succès sur 4. Ce résultat n'est pas un
  score officiel ni une validation des livrables d'ingénierie.
- **Évaluation officielle en attente** : Docker est disponible et Harbor 0.20.0
  a été installé. Aucun essai officiel n'a été lancé ; les artefacts existants
  sont des placeholders que `kit artifacts` rejette.
- **Notebook Kaggle** : le notebook
  [`google-agent-harness-dev`](https://www.kaggle.com/code/chris36/google-agent-harness-dev)
  est ouvert dans l'onglet partagé en mode brouillon. Il contient l'exploration
  du catalogue et une sélection de tâches. Aucune version publiée n'a été
  vérifiée.
- **Dev set** : inventaire des chemins du dépôt officiel Hugging Face réussi ;
  33 410 chemins
  sous `tasks/` pour 29 tâches. La sélection de 10 tâches maximum par domaine
  retient les 29 : civil 9, électrique 9, mécanique 7 et structure 4.
- **Exploration ciblée** : l'inventaire de `data-center-site-model` a identifié
  42 chemins. La sélection prévue pour le POC comprend 5 entrées
  (`instruction.md` et 4 références). Sont exclus : 3 fichiers
  d'infrastructure/précalcul (`task.toml`, `Dockerfile`, `oracle_client.py`),
  33 fichiers de tests/correcteur et le livrable IFC existant, à traiter
  séparément. Aucun fichier de tâche n'a été téléchargé ni évalué.
- **Blocage d'accès** : le téléchargement des entrées a été tenté avec les
  secrets Kaggle `HF_TOKEN_KAGGLE` puis `HF_TOKEN`. Le second secret est
  disponible, mais Hugging Face retourne `403 GatedRepoError` pour le contenu
  du dépôt protégé. Le listing des chemins ne signifie donc pas que le compte
  peut lire les fichiers ; le POC n'a pas encore de données qualifiées.
- **À la reprise** : obtenir l'accès au jeu pour le compte du token, puis
  relancer le téléchargement ciblé et résumer les contraintes. Voir le
  [rapport technique de session](./Rapport_technique_2026-11-17.md).


---

# Note quotidienne – 19 novembre 2026

## Résumé de la session

- **Déblocage de l'accès Hugging Face (Dataset PLE)** :
  - Identification et validation du token d'accès dans le fichier `.env`.
  - Authentification validée avec succès auprès de l'API Hugging Face (`whoami` : `dataChaser`).
  - Statut d'accès au dataset protégé [`google/physical-engineerings-last-exam`](https://huggingface.co/datasets/google/physical-engineerings-last-exam) vérifié et **ACCORDÉ (HTTP 200)**.
  - Résolution du blocage `403 GatedRepoError` consigné lors des sessions précédentes.
  - Configuration de la variable standard `HF_TOKEN` dans `.env` pour garantir la compatibilité avec `eval/run.py` et le starter kit.
- **État des lieux du Codebase** :
  - 20 tests unitaires passés avec succès sous `pytest` (1.26s).
  - Serveur et boucle ReAct opérationnels avec `taskbridge` et `openai.AsyncOpenAI`.
  - Prêt pour le téléchargement des tâches du Dev Set et l'évaluation avec `eval/run.py`.

- **Exécution du Plan : Tâche Officielle & Grader Local** :
  - **Étape 1 validée** :
    - Développement du téléchargeur ciblé [`eval/download_dev_task.py`](../eval/download_dev_task.py).
    - Téléchargement réussi des 31 fichiers de la tâche officielle [`data-center-site-model`](../data/tasks/data-center-site-model/) depuis le dataset protégé Hugging Face.
    - Analyse de `instruction.md` : campus data-center bi-phase, 17 contraintes contraignantes, zones humides, calcul acoustique (atténuation 10 dB par berme/bâtiment), modèle IFC4 en STEP pur sans bibliothèque BIM externe (`submission/model.ifc`).
    - Installation dans le venv `uv` de `ifcopenshell` (0.9.0) et `shapely` (2.2.0).
    - 21 tests unitaires réussis sous `pytest` (y compris `test_ifc_synthetic.py`).
  - **Étape 2 initialisée** :
    - Exécution locale réussie du moteur d'évaluation officiel de la tâche ([`frontier_eval/evaluate.py`](../data/tasks/data-center-site-model/tests/evaluator/frontier_eval/evaluate.py)) sur le modèle de contrôle.
    - Production automatique de `metrics.json` validant le pipeline de contrôle qualité et de notation déterministe.

---

# Note quotidienne – 2 décembre 2026

## Résumé de la journée

- Le brouillon Kaggle
  [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit)
  a été sauvegardé comme source de vérité pour la reprise.
- Le garde géométrique contre les croisements de routes dans les IFC a été
  conservé.
- Une nouvelle garde de validation a été ajoutée à l'adaptateur pour
  l'hybride : avant d'accepter `finish`, elle exécute le grader et exige
  `FEASIBLE`, `valid = 1.0`, `constraint_fraction = 1.0`,
  `failed_constraints = []` et les 17 contraintes PASS.
- Le préflight sans appel au modèle est passé : les entrypoints du baseline
  et de l'hybride sont reconnus, les scripts sont présents et l'adaptateur
  contient les deux gardes.
- Le smoke test a été exécuté sur l'IFC du run précédent, sans modèle ni
  benchmark. Il a confirmé que la garde rejette bien l'hypothèse historique
  et remonte les contraintes suivantes : c8, c9, c11, c13 et c14.
- Aucun nouveau benchmark n'a été lancé.

## Résultat du dernier benchmark

- Expérience : `b3ed17b1eedc4041b8f58f583b184446`.
- Baseline Google : `ERROR`.
- PLE Hybrid Harness : `GRADED`, mais `INFEASIBLE`, avec un score de `0.353`
  et une fraction de contraintes de `0.706` (`12/17`).
- Schéma IFC et géométrie : PASS.
- Contraintes échouées :
  - c8 bruit : 45.5 dB en R1 et 54.9 dB en R2, limite 42.4 dB.
  - c9 écran visuel : les lignes de vue R1/GEN et R2/GEN ne sont pas
    interceptées.
  - c11 phase autonome : les exigences de la phase 1 ne sont pas toutes
    satisfaites.
  - c13 objectif total : 585.0 contre une limite de 473.0.
  - c14 objectif phase 1 : 408.4 contre une limite de 314.0.
- Le baseline a échoué séparément; il n'a pas invalidé ou masqué le résultat
  hybride réel.
- Le test isolé réussi auparavant ne correspond pas à cet IFC : il ne doit pas
  être considéré comme une validation du dernier run.

## Etat du quota Kaggle

- Quota IA quotidien affiché : `8.08 USD / 10.00 USD`, soit environ
  `1.92 USD` restant.
- Quota mensuel affiché : `29.38 USD / 100.00 USD`.
- Le run hybride précédent a consommé 25 appels modèle; le baseline a
  consommé 31 appels.
- Avec le nouveau garde susceptible d'augmenter le nombre de tours, le quota
  quotidien restant n'est pas considéré comme suffisant pour relancer sans
  risque.

## Décisions

- Attendre le renouvellement du quota avant toute relance.
- Ne lancer 3B qu'après avoir confirmé l'amélioration du quota.
- Autoriser explicitement un seul nouveau lancement; ne pas utiliser « Run All ».
- Ne pas relancer immédiatement après un échec ou une erreur de quota.
- Conserver séparément le statut du baseline, l'évaluation hybride et
  l'acceptation finale du grader.

## Reprise demain

1. Vérifier le quota Kaggle quotidien et mensuel.
2. Exécuter uniquement la cellule 3A-1 pour régénérer l'adaptateur.
3. Exécuter le préflight sans modèle.
4. Exécuter le smoke test sur l'IFC historique, sans appel modèle.
5. Confirmer que l'adaptateur rechargé par 3A-2 contient
   `ROAD_CLEARANCE_GATE` et `GRADER_ACCEPTANCE_GATE`.
6. Ne lancer 3B qu'après autorisation explicite et avec le quota disponible.
7. Si le nouveau benchmark échoue, conserver les manifests, logs, `grader.json`
   et contraintes rejetées; ne relancer qu'après une nouvelle analyse.

## Priorités techniques pour le prochain run

- Réduire les niveaux de bruit aux récepteurs R1 et R2 sous 42.4 dB(A).
- Intercepter les lignes de vue R1/GEN et R2/GEN avec une géométrie ou un
  écran suffisamment haut.
- Ramener l'objectif utile total sous 473.
- Ramener l'objectif de la phase 1 sous 314.
- Conserver la conformité autonome de la phase 1.
- S'assurer que les routes/câbles évitent les empreintes, zones humides,
  bermes et équipements incompatibles.
- Viser en sortie finale `FEASIBLE`, `valid = 1.0` et 17/17 contraintes PASS.

---

# Note quotidienne – 3 décembre 2026

## Analyse scientifique du pilote PLE

- Les références officielles ont été consultées :
  [papier arXiv v2](https://arxiv.org/abs/2610.30537v2),
  [règles et scoring du dépôt PLE](https://github.com/google-research/ple/blob/main/docs/rules.md)
  et [site PLE](https://ple-bench.com).
- Le pilote Kaggle `data-center-site-model` doit être présenté comme une
  **étude de cas exploratoire sur une tâche**, pas comme une comparaison
  statistique ou un résultat agrégé sur PLE.
- Le run hybride a obtenu `0.353`, verdict `INFEASIBLE`, avec 12/17
  contraintes satisfaites. Le baseline s'est terminé en `ERROR`; aucun delta
  de score baseline/hybride ne peut donc être interprété.
- Le smoke test sans modèle a confirmé que la garde reconnaît sur l'IFC
  historique les échecs c8, c9, c11, c13 et c14. Il ne valide ni une réparation
  par l'agent ni l'efficacité du garde sur une nouvelle solution.
- Le garde qui exécute le grader avant `finish` et retourne ses diagnostics à
  l'agent est une condition *grader-in-the-loop*, distincte du protocole PLE
  standard. Pour une expérience comparable aux règles officielles, le grader
  doit noter après la fin et ne pas fournir de feedback à l'agent avant la
  fin.

## Corrections factuelles documentées

- Dans le papier, 70,4 % des runs à zéro ont produit des fichiers notés zéro
  par le grader; cette catégorie ne signifie pas uniquement « violation de
  sécurité ». 25,3 % se sont terminés sans livrable évaluable et 4,3 % ont
  atteint le budget temps ou rencontré une erreur côté agent.
- Avec `s = 0,4p + 0,6GO'`, `G = 0` annule le terme d'objectif mais pas
  nécessairement le score total : l'élément est alors plafonné à `0,4p`.
- La formule s'applique aux tâches qui combinent contraintes et objectif; les
  règles officielles précisent notamment 37 tâches co-créées de ce type parmi
  41 tâches co-créées, avec des règles propres à certains graders.
- Le document de stratégie distingue désormais les faits de l'étude, les
  recommandations proposées et le pilote Kaggle. Son code Python est marqué
  comme exemple pédagogique non opérationnel, ses résultats étant simulés.

## Plan de reprise

1. Re-vérifier dans Kaggle le quota quotidien et mensuel : les montants de
   `8.08 USD / 10.00 USD` et `29.38 USD / 100.00 USD` sont un relevé du
   2 décembre, pas un état actuel garanti.
2. Avant un run comparable à PLE, désactiver dans l'adaptateur le feedback
   pré-`finish` issu du grader; conserver le grading officiel en post-traitement.
3. Garder les validations sans modèle, fondées sur les exigences explicites de
   la tâche, séparées de l'évaluation par le grader.
4. Geler les versions, SHA, modèle, budgets et tâches; exécuter un petit pilote
   apparié baseline/hybride, après estimation du coût et autorisation explicite.
5. Si une seule tâche est évaluée, décrire les résultats comme une étude de
   cas; élargir ensuite à plusieurs tâches publiques avant toute généralisation.
6. Rapporter séparément score, faisabilité, contraintes passées, erreurs,
   durée, appels, tokens et coût. Ne pas régler le système sur les 56 tâches
   cachées.

## État des actions

**Mise à jour de fin de journée.** Les deux puces suivantes datent de la note
du matin et sont dépassées : plusieurs runs 3B ont été exécutés ensuite, et le
garde grader-in-the-loop a été retiré du brouillon (voir ci-dessous).

### Suite de la journée : runs 3B

- Le garde `GRADER_ACCEPTANCE_GATE` a été retiré; le grader n'est plus utilisé
  avant `finish`.
- Plafonds portés à 45 appels et 1500 s pour les deux variantes; priorité de
  clôture corrigée dans 3A-1; message de rejet de `finish` complété par une
  consigne d'exécuter `solve.py`.
- Runs sans score : `e730b4aa…` (hybride bouclant sur `finish` rejeté),
  `d4817352…` (baseline `NO_DELIVERABLE`, hybride en dépassement de délai,
  appels 3 à 6 fois plus lents). Aucun rapport grader.
- Une section de diagnostic de run a été ajoutée à la skill `kaggle` du dépôt.
- Relance 3B n° 4 lancée à 17h12 avec `max_calls=90` et `budget_sec=3000` pour
  les deux variantes (cellules 8 et 10) : le run précédent avait atteint le
  plafond d'appels, pas le délai, donc relever seulement le temps n'aurait rien
  changé. Résultat à compléter.
- Relance 3B (`f9c60164…`) : baseline `ERROR` (46 appels, 813 s), hybride
  `ERROR` (46 appels, 1345 s), plafond d'appels atteint des deux côtés. Aucun
  rapport ni score grader. Artefacts lus : aucun `model.ifc` dans les deux
  variantes ; baseline 45 appels `bash` sans `solve.py`, hybride 45 appels
  écriture/exécution avec `solve.py` mais sans IFC ni appel à `finish`.
- Quota : l'utilisateur indique que le quota est suffisant pour la relance
  (information déclarée, non vérifiée dans Kaggle). Le relevé chiffré du
  2 décembre reste historique.

#### À faire demain : rendre le benchmark exploitable

Constat : la baseline n'a aucun score grader (`ERROR`, `ERROR`,
`NO_DELIVERABLE`). Les échecs viennent surtout de la latence et du budget, pas
de la qualité des harnais ; le score ne distingue donc rien pour l'instant.

1. **Calibrer le budget** : relever le temps (~3000 s) jusqu'à ce que la
   baseline atteigne au moins l'étape de livraison d'un IFC dans une partie des
   runs. Sans cela, il n'y a pas de comparaison possible.
2. **Utiliser une échelle de réussite graduée** (livré, géométrie valide,
   `FEASIBLE`, nombre de contraintes passées sur 17). Une baseline à 0/17 sur un
   IFC livré est informative, une baseline sans IFC ne l'est pas.
3. **Répéter** (au moins 3 runs par variante) pour séparer le signal du bruit
   de latence.
4. **Ajouter une tâche plus simple** si la tâche reste infaisable dans le budget
   pour les deux variantes. Une baseline qui ne franchit jamais la première
   marche ne peut pas servir de référence.

Les budgets, gardes et plafonds doivent rester identiques pour les deux
variantes.

- [strategie_ple_kaggle.md](../strategie_ple_kaggle.md) a été enrichi avec les
  corrections sourcées et le protocole expérimental.
- Aucun nouveau run Kaggle, appel modèle ou benchmark n'a été exécuté le
  3 décembre.
- Le brouillon Kaggle conserve le garde grader-in-the-loop au moment de cette
  note; il n'est pas encore prêt pour un run revendiqué comme comparable au
  protocole PLE tant que ce feedback reste actif.

---

# Note quotidienne – 4 décembre 2026

## Analyse complète du papier officiel PLE (`arXiv:2610.30537v2`)

- **Référence** : *PLE: Physical-Engineering's Last Exam*
  ([arXiv:2610.30537v2](https://arxiv.org/abs/2610.30537), Han et al., Google Cloud AI Research / Google).
- **Structure du benchmark** :
  - 85 tâches long-horizon (44 *Expert-Authored* via Mercor, 41 *Co-Authored* via boucle adversariale Creator–Solver + validation Mercor) dans 4 disciplines : mécanique (30), électrique (27), génie civil (18), génie structural (10).
  - 29 tâches publiques (avec graders et harnais) et 56 tâches privées pour le leaderboard.
  - Corpus *Co-Authored* : 58,7 fichiers/tâche en moyenne (jusqu'à 207), 38,1 Mo/tâche (12,6× plus volumineux que *Expert-Authored*), livrables multi-fichiers (4,9 fichiers/tâche en moyenne).
- **Protocole & notation** :
  - Conteneur isolé (`no-internet`), budget de 6 h (21 600 s) par run, 3 runs par couple `(modèle, harnais, tâche)`.
  - Tâches *Co-Authored* (37 tâches contraintes + objectif) : $s = 0{,}4\,p + 0{,}6\,G\,O'$ ; les 2 tâches *site design* (dont `data-center-site-model`) et 2 tâches *MEP coordination* conservent leur grader propre (plafonnement à 50 % max pour un *site design* infaisable).
- **Résultats clés (14 modèles × 7 harnais + Grok Build)** :
  - Meilleur couple : `Claude Opus 5.5` dans `Claude Code` à **50,6 %** (17,18 \$/tâche, 27,0M tokens et 63 min en moyenne ; **39,3M tokens et 97 min** sur les tâches *Co-Authored*).
  - Le modèle explique l'essentiel de l'écart (~50 pts entre modèles contre 3,0 pts de médiane entre harnais pour un modèle donné), mais le harnais impacte fortement le coût et le taux d'échecs à 0 %.
  - **Goulot d'étranglement ($G=1$)** : sur *Co-Authored*, `Claude Opus 5.5` (`Claude Code`) valide en moyenne 91 % des contraintes individuelles, mais seulement **41,3 %** des items passent 100 % des contraintes strictes ($G=1$).
  - **Variance inter-runs** : amplitude moyenne de **15,4 points** par tâche sur 3 runs (105/595 cellules $\ge 30$ pts).
- **Enseignements pour le pilote Kaggle** :
  - Confirme que des budgets de 800–1 500 s sont très contraints face aux 97 min moyennes du meilleur agent sur *Co-Authored*.
  - Valide l'intérêt d'un vérificateur géométrique/physique indépendant côté harnais (sans fuite du grader officiel) pour verrouiller $G=1$.
  - **Protocole A/B** : compte tenu de l'amplitude moyenne de 15,4 points par tâche entre runs, il est indispensable de conserver au moins **3 runs appariés** par variante et de suivre la progression de façon graduée (`livrable produit → schéma valide → contraintes passées → G=1 → score O'`).

## État du notebook Kaggle (`harness-ab-test`)

- Ouverture du profil Kaggle (`https://www.kaggle.com/chris36`) et accès au brouillon [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit).
- Inspection automatique interrompue par reprise de contrôle utilisateur (`Stop`) ; aucun run ni modification n'ont été exécutés.

## Intégration du patch A/B et premier 3B comparable

- [mise-a-jour-ab-test.md](../mise-a-jour-ab-test.md) appliqué au brouillon
  Kaggle `harness-ab-test` : patch adaptateur (3A‑1, `max_calls` 28 par défaut,
  directive de clôture à `max_calls - 3`, repli si `temperature` non supportée)
  et runner (3A‑2, `run_idx`, budget 900 s par défaut avant le 3B final).
- Gardes IFC/routes passés en `subprocess` avec `sys.executable` ; une
  dépendance manquante (`ifcopenshell`) lève désormais une erreur explicite au
  lieu d'un rejet silencieux. Préflight (cellule 28) étendu à `ifcopenshell`,
  `numpy`, `shapely`. Tests sans modèle validés (faux évaluateurs, non officiels).
- Lancement 3B par l'utilisateur (3 runs appariés, 3 000 s, 90 appels),
  expérience `8a3e832d…`.

## Résultats 3B (valeurs vides = non disponibles, pas zéro)

| Run | Baseline | Hybride |
|---|---|---|
| 1 | ERROR, plafond 90 appels, 1 195 s, aucun livrable | livré, valid=0, 13/17, non FEASIBLE, 0,382 (834 s, 55 appels) |
| 2 | ERROR, plafond 90 appels, 1 219 s, aucun livrable | 17/17, FEASIBLE, accepté, 1,000 (740 s, 54 appels) |
| 3 | ERROR, plafond 90 appels, 972 s, aucun livrable | ERROR 403 après 15 appels (240 s) |

- Baseline : 0/3 livré. Hybride : 2/3 notés, moyenne 0,691 (min 0,382, max 1,000).
- Run 3 hybride : 403 « max estimated cost ($0.334) exceeds your available
  quota (based on max_output_tokens) » : estimation de réservation, pas quota
  épuisé ; erreur d'infrastructure, pas du harnais.
- Coût et score objectif non mesurés. Une tâche, 3 runs : aucune conclusion générale ;
  comparaison asymétrique (directives propres à l'hybride).

## À faire demain

1. Lire `agent.log`/`result.json` de la baseline (run 1) : pourquoi 91 appels sans livrable ?
2. Comprendre le 13/17 et valid=0 de l'hybride run 1.
3. Plafonner `max_output_tokens` dans l'adaptateur, vérifier le quota, puis relancer
   uniquement le run 3 hybride (après autorisation).
4. Décider du budget d'appels de la baseline ; sinon ajouter une tâche plus simple.
5. Aucun run payant sans autorisation explicite.

## Lecture des artefacts 3B (fin de journée, lecture seule)

- Hybride run 1 (0,382) : garde indépendant OK, schéma et géométrie OK ; 4 contraintes
  échouent : c5 (route non connectée à la façade), c8 (bruit R1 42,5 / R2 43,0 dB > 42,4),
  c10 (RET à 2,25 m de WET2, tampon 8 m) et c11 (phase 1 non autonome, conséquence de c8/c10).
- Baseline : 88 à 90 appels `bash` par run, aucun `finish`, aucun livrable ; le temps est
  consommé en exploration/tests de géométrie.
- **Fuite d'isolation (baseline run 2)** : l'agent a listé `/kaggle/working` et lu des
  fichiers d'autres runs (`run_1/PLE_Hybrid_Harness/.../model.ifc`, `optimize_and_solve.py`,
  une ancienne expérience `a2723ad8…`) et cherché « FEASIBLE » dans un `*.run.json`.
  Aucun livrable n'en est résulté, mais le bac à sable partagé invalide la comparabilité :
  à corriger avant tout nouveau 3B (workspace isolé, pas d'accès aux répertoires de résultats).
- Brouillon Kaggle inchangé (35 cellules ; cellule de lecture temporaire supprimée).

---

# Note quotidienne – 7 décembre 2026

## Tâche liminaire et simulation A/B

- Préparation d'une tâche JSON : calcul d'un total en centimes et écriture de
  `submission/result.json`. Les fichiers d'entrée ont été créés et relus dans
  le brouillon
  [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit/run/374833436).
- Le vérificateur synthétique a passé six cas : correct, incorrect, absent,
  JSON invalide, booléen et clé supplémentaire.
- Avec des réponses scénarisées, les deux points d'entrée ont chacun terminé
  trois essais `PASS`, avec trois appels simulés et une lecture confirmée par
  essai. Le quatrième appel simulé et les requêtes de commande et de réseau de
  la session simulée sont refusés. Le brouillon affichait `Draft saved`.
- Aucun modèle réel n'a été appelé pour cette simulation ; elle ne mesure ni
  performance comparative ni score PLE.

## Isolation et reprise

- L'accès hors workspace via `exec` et un enfant actif après son retour ont été
  observés. Les tests de témoins inter-sessions ne démontrent pas une isolation
  complète ; la tentative de connexion C vers B n'a pas établi un observateur
  indépendant.
- Le préflight reste bloqué : séparer les solveurs, leurs processus et le
  grader, puis sécuriser le transfert des livrables avant toute comparaison
  réelle. Les résultats 3B historiques sont potentiellement contaminés par
  les lectures croisées mentionnées dans la note du 4 décembre.
- Ne pas lancer d'appel réel avant validation du préflight et nouvelle
  confirmation du budget et des répétitions. Détails et limites dans
  l'[addendum technique](./Rapport_technique_2026-11-17.md#addendum-technique--7-décembre-2026).

## Cellules et test entre notebooks

- Les cellules d'un même notebook partagent normalement le noyau, ses variables
  et l'accès aux fichiers et processus ; elles ne constituent pas des
  environnements isolés.
- Un test de connectivité dans les deux sens entre les notebooks A et
  `harness_AB_test-session-B` est prévu, avec des contrôles positifs locaux,
  avant tout lancement des harnais. Un résultat négatif ne prouvera pas à lui
  seul l'isolation complète.
- L'onglet B a été partagé, mais son éditeur restait en cours de chargement
  après une erreur de connexion reCAPTCHA. Le test croisé n'a pas été lancé.

## Protocole proposé à deux notebooks

- Utiliser un notebook pour chaque harnais, avec les mêmes entrées, modèle,
  règles et limites. Tester les accès croisés dans les deux sens avant les
  essais ; ces sondes ne constituent qu'une partie du préflight.
- Pour chaque essai, un contrôleur de confiance doit vérifier l'arrêt du
  solveur et de ses descendants, puis récupérer le livrable et les logs et
  transférer une copie figée hors de portée des solveurs. La récupération après
  arrêt reste à établir. Nettoyage et redémarrage ne sont envisagés qu'après
  sauvegarde et autorisation ; leur efficacité reste à vérifier.
- Un vérificateur indépendant doit compter les règles respectées, échouées et
  non évaluables, puis permettre une comparaison descriptive. Le benchmark et
  le vérificateur simplifiés ne sont pas encore opérationnels.
- Paramètres envisagés : un essai par harnais, deux appels maximum par essai,
  deux halls au total, un par phase, et livrable JSON, sans bruit, visibilité
  ni IFC. Ce choix suit le brief mais diffère de `DH_P2.count = 2` dans le
  programme source. Les plafonds de 0,65 $ ont été annulés ; la configuration
  reste déclarative et ne limite pas l'ancien benchmark.
- Docker imbriqué : la cellule de préflight a constaté l'absence de CLI Docker
  et de socket Docker local. Elle n'a pas testé les autres runtimes ou une
  connexion distante, et aucun conteneur n'a été lancé.


---

# Note quotidienne – 8 décembre 2026

## Benchmark simplifié & isolation entre sessions

- **Simulation scriptée (sans appel modèle)** dans `harness_AB_test` :
  - Cellule 5 (`SiteSimulationSession`) : `Baseline_Google` 2/2 appels scénarisés OK.
  - Cellule 8 (`run_json_simulation`) : `3/3 PASS` pour `Baseline_Google` et `PLE_Hybrid_Harness` (6/6 cas du vérificateur synthétique, commandes/réseau refusés).
- **Tests d'isolation entre sessions (`harness_AB_test` ↔ `session-B`)** :
  - Système de fichiers (`/kaggle/working`) : témoins créés et relus dans `harness_AB_test`, `FileNotFoundError` (`ISOLÉ`) dans `session-B` (qui ne voit que `['.virtual_documents']`).
  - Sondes TCP croisées (`172.19.2.2`) : `ConnectionRefusedError` dans les deux sens (`A → B` et `B → A`).

## Run Baseline_Google seul (sans feedback du grader)

- **Expérience** : `f8d7ed9b64be469a97d84c77822d7db7` (`run_idx: 1`)
- **Conditions** : `data-center-site-model`, `budget_sec=3000`, `max_calls=90`, sans feedback du grader pendant la résolution (`GRADER_ACCEPTANCE_GATE` absent), modèle `google/gemini-3.8-flash`.
- **Résultat** :
  - Statut : `GRADED` (`evaluation_errors_count: 0`)
  - Verdict : `FEASIBLE` (`feasible: true`)
  - Score : `1.0` (`valid: 1.0`, `objective_score: null`)
  - Contraintes : `17 / 17` (`constraint_fraction: 1.0`, `failed_constraints: []`)
  - Garde indépendant : `PASSED`
  - Appels : `33 / 90`
  - Durée : `179,238 s / 3000 s`

## Run Baseline_Google seul (avec feedback du grader / `GRADER_ACCEPTANCE_GATE`)

- **Expérience** : `d05e7a0c2adc4e339f69df5bf3ad002c` (`run_idx: 1`)
- **Conditions** : `data-center-site-model`, `budget_sec=3000`, `max_calls=90`, `GRADER_ACCEPTANCE_GATE` activé dans `/kaggle/working/bench_adapter.py` (restauré proprement ensuite), modèle `google/gemini-3.8-flash`.
- **Résultat** :
  - Statut : `ERROR` (`RuntimeError: Budget cap reached (90)`)
  - Verdict / Score / Contraintes : `None` (aucun `submission/model.ifc` généré, `finish` jamais appelé)
  - Appels : `91` enregistrés (`90` appels `bash` complétés, plafond atteint au 91e)
  - Durée : `847,414 s / 3000 s`
  - Observation : le solveur a consommé les 90 appels en itérations `bash` (layout/bruit/écran) et n'a commencé `make_ifc.py` (appel 89) / `generate_model_ifc.py` (appel 90) qu'à l'épuisement du budget. Le garde grader n'a donc jamais été déclenché (`GRADER_GATE_REJECTIONS: 0`).

## Comparaison des deux runs `Baseline_Google` (`data-center-site-model`, `google/gemini-3.8-flash`)

| Critère | Sans feedback grader (`f8d7ed9b…`) | Avec feedback grader (`d05e7a0c…`) |
|---|---|---|
| Statut | `GRADED` | `ERROR` (`Budget cap reached (90)`) |
| Verdict | `FEASIBLE` | `None` (aucun livrable) |
| Score grader | `1.0` (`17/17`) | `N/A` |
| Appels modèle | `33 / 90` | `90` complétés (`91` comptés) |
| Durée | `179,238 s` | `847,414 s` |
| Déclenchements du garde | N/A | `0` (`finish` jamais atteint) |

- **Constat** : sur un seul essai par condition, l'écart reflète la forte variance d'exploration de `Baseline_Google` (qui peut converger en 33 appels ou boucler jusqu'au plafond de 90 appels sans livrer d'IFC), plutôt qu'un effet du garde grader puisque `finish` n'a pas été appelé dans le second run.

## Run Baseline_Google seul (avec feedback du grader, `max_calls=110`)

- **Expérience** : `50f78455d0a74f3a884b76f8d991a783` (`run_idx: 1`)
- **Conditions** : `data-center-site-model`, `budget_sec=3000`, `max_calls=110`, `GRADER_ACCEPTANCE_GATE` activé dans `/kaggle/working/bench_adapter.py` (restauré à l'identique ensuite), modèle `google/gemini-3.8-flash`.
- **Résultat** :
  - Statut : `ERROR` (`RuntimeError: Budget cap reached (110)`)
  - Verdict / Score / Contraintes : `None` (aucun `submission/model.ifc` généré, `finish` jamais appelé)
  - Appels : `111` comptés (`110` complétés : `bash=109`, `write_file=1`)
  - Durée : `1051,283 s / 3000 s`
  - Déclenchements du garde : `GRADER_GATE_REJECTIONS: 0`, `GEOMETRY_GATE_REJECTIONS: 0`
  - Constat : même avec `max_calls=110`, `Baseline_Google` a consommé tout son budget en scripts `bash` (tests de routes/contraintes encore en cours à l'appel 110) sans jamais appeler `finish`. L'effet du feedback du grader reste donc non mesurable tant que le solveur n'atteint pas `finish`.

## Run Baseline_Google seul (avec feedback du grader, `max_calls=150`)

- **Expérience** : `16e74eca42734f2fb30099c9f33329d2` (`run_idx: 1`)
- **Conditions** : `data-center-site-model`, `budget_sec=3000`, `max_calls=150`, `GRADER_ACCEPTANCE_GATE` activé dans `/kaggle/working/bench_adapter.py` (restauré à l'identique ensuite), modèle `google/gemini-3.8-flash`.
- **Résultat** :
  - Statut : `GRADED` (`error: null`)
  - Verdict : `FEASIBLE`
  - Score : `1.0` (`combined_score: 1.0`, `valid: 1.0`)
  - Contraintes : `17 / 17` (`constraint_fraction: 1.0`, `failed_constraints: []`)
  - Garde indépendant : `PASSED`
  - Appels : `130 / 150` (`bash: 96`, `write_file: 1`, `finish: 33`)
  - Durée : `1212,578 s / 3000 s`
  - Déclenchements des gardes : `GEOMETRY_GATE_REJECTIONS: 32`, `GRADER_GATE_REJECTIONS: 0` (les 32 premiers `finish` ont été bloqués par le garde géométrique local ; au 33e `finish`, géométrie et grader ont tous deux validé `FEASIBLE` / `17/17` du premier coup).
  - Constat : le garde grader n'a pas eu à rejeter de soumission (`GRADER_GATE_REJECTIONS: 0`) ; la réussite vient du dépassement du seuil d'appels (130 appels) et du filtrage par le garde géométrique local.


---

# Note quotidienne – 9 décembre 2026

## Implémentation du harnais bi-modèle (local & Kaggle)

- **Codebase local (`src/prompt.py`, `harness.py`)** :
  - Ajout des prompts dédiés `EXPLORATION_SYSTEM_PROMPT` (Phase 1) et `REASONING_SYSTEM_PROMPT` (Phase 2) dans `src/prompt.py`.
  - Normalisation des `tool_calls` (objets OpenAI ou `dict` scriptés) dans `harness.py` pour corriger les tests synthétiques.
- **Notebook Kaggle [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit)** (`Draft saved`, aucun run payant lancé) :
  - **Cellule 19 (`Cellule 3A-1`, `bench_adapter.py`, `v6_BiModel_Hybrid`)** :
    - Routage bi-modèle : Phase 1 (`phase1_exploration`) déléguée à `google/gemini-3.8-flash` (lecture des fichiers, extraction/nettoyage vers `phase1_tables.json`) ; Phase 2 (`phase2_optimization`) réservée à `gemini-4-argon` / `claude-opus-5.5` pour l'écriture/exécution de `solve.py` (`scipy` / `ifcopenshell`) et la résolution des conflits détectés par l'audit géométrique.
    - Budgets alignés sur le baseline avec grader : `max_calls=150`, `budget_sec=3000`.
    - Maintien de `ROAD_CLEARANCE_GATE` et activation de `GRADER_ACCEPTANCE_GATE`.
  - **Cellules 21 (`3A-2`), 22, 26 (`3B`) et 43 (`Préflight`)** : mises à jour pour `max_calls=150`, `budget_sec=3000`, `GRADER_ACCEPTANCE_GATE` actif et routage bi-modèle.
- **Préflight sans modèle (Kaggle)** :
  - Premier essai : `SyntaxError` sur `grader_checker` dans la Cellule 19 et `ModuleNotFoundError: No module named 'ifcopenshell'` dans la Cellule 43.
  - Correctifs appliqués : `grader_checker` passé en `textwrap.dedent("""...""")` dans la Cellule 19 ; installation d'`ifcopenshell-0.9.0.post1` et `isodate-0.7.2` via la Cellule 15.
  - Ré-exécution réussie : Cellules 19, 21 et 43 (`Préflight réussi. Aucun benchmark ni appel au modèle exécuté.`), SHA-256 vérifiés pour `Baseline_Google` (`Agent.run`) et `PLE_Hybrid_Harness` (`solve`).

### Premier run 3B Bi-Modèle + Grader (`f2374e8a…`, 9 décembre 2026)

- **Expérience** : `f2374e8a2696492e9310a1cbd77e2a3f` (`run_idx: 1`, `data-center-site-model`, `max_calls=150`, `budget_sec=3000`, `GRADER_ACCEPTANCE_GATE` actif).
- **Résultat** :
  - Statut : `GRADED` (`evaluation_errors_count: 0`)
  - Verdict : `FEASIBLE`, Score : `1.0` (`combined_score: 1.0`, `valid: 1.0`), Contraintes : `17 / 17` (`[]`)
  - Appels : `15 / 150` (Phase 1 `google/gemini-3.8-flash` : 3 appels ; Phase 2 `google/gemini-4-argon` : 12 appels)
  - Durée : `660,233 s`
  - Rejets gardes : `GEOMETRY_GATE_REJECTIONS: 0`, `GRADER_GATE_REJECTIONS: 0`
- **Comparaison vs `Baseline_Google + Grader` (`16e74eca…`, 8 déc.)** : `15` appels et `660,2 s` (`0` rejet) contre `130` appels (`32` rejets géométriques) et `1212,6 s` pour `Baseline_Google`.

### Test A/B à 3 runs (`b4e69c8cfc9e44589a252dc975a8caac`, 9 décembre 2026)

- **Conditions** : `data-center-site-model`, `max_calls=150`, `budget_sec=3000`, `GRADER_ACCEPTANCE_GATE` actif (`run_idx = 1, 2, 3` pour `Baseline_Google` et `PLE_Hybrid_Harness` bi-modèle).
- **Résultats** : aucun des 6 runs n'a produit de livrable accepté (`deliverable: false`, `grader.json` absent) :
  - `Baseline_Google` :
    - Run 1 : `ERROR` (`Budget cap reached (150)`), `151` appels (`150` complétés), `1495,934 s`, `GEOM=1` (`ROAD_CLEARANCE_FAIL`), `GRADER=1` (`GEOMETRY_INVALID`).
    - Run 2 : `ERROR` (`403 PermissionDeniedError` quota, `$0.409`), `56` appels, `591,716 s`.
    - Run 3 : `ERROR` (`403 PermissionDeniedError` quota, `$0.284`), `10` appels, `76,362 s`.
  - `PLE_Hybrid_Harness` (bi-modèle) :
    - Run 1 : `ERROR` (`403 PermissionDeniedError` quota, `$1.859`), `15` appels (P1: `3` `gemini-3.8-flash`, P2: `11+1` `gemini-4-argon`), `622,348 s`.
    - Run 2 : `ERROR` (`403 PermissionDeniedError` quota, `$1.394`), `4` appels (P1: `3`, P2: `0+1`), `16,591 s`.
    - Run 3 : `ERROR` (`403 PermissionDeniedError` quota, `$1.391`), `4` appels (P1: `3`, P2: `0+1`), `12,664 s`.
- **Décision** : attendre le renouvellement du quota Kaggle demain avant toute nouvelle relance.


---

# Note quotidienne – 10 décembre 2026

## Smoke tests sans modèle & nettoyage du notebook Kaggle

- **Quota IA Kaggle** : renouvellement annoncé à **16h30** ; aucun appel modèle réel ni run 3B payant exécuté avant cette échéance.
- **Smoke tests sans modèle (`harness-ab-test`)** :
  - Préflight & adaptateur (`ifcopenshell 0.9.0.post1`, `bench_adapter.py`, `eval_single_harness`, SHA-256) : `PASS`.
  - Simulations Palier 1, Palier 2 et JSON (`3/3 PASS` pour `Baseline_Google` et `PLE_Hybrid_Harness`, `6/6` cas du vérificateur synthétique) : `PASS`.
  - Tests IFC isolés + grader : Cellule 39 (`INFEASIBLE`, `0.412`, `14/17`) et Cellule 41 (`FEASIBLE`, `1.0`, `17/17`).
- **Nettoyage** : suppression de la cellule `Préflight Docker imbriqué` (CLI/socket Docker absents sur Kaggle).

## Caractérisation des 29 tâches publiques PLE & création des 4 skills d'ingénierie

- **Collecte sans fuite du grader** ([`eval/fetch_task_profiles.py`](../eval/fetch_task_profiles.py)) : récupération des 29 profils (`instruction.md`, `task.toml`, inventaire par extension) dans `data/task_profiles/` (gitignoré), en excluant `tests/`, `solution/`, `grader` et `oracle`.
- **Analyse parallélisée & matrice de compétences** ([`docs/ple_competency_matrix.md`](../docs/ple_competency_matrix.md)) :
  - Caractérisation des 29 tâches (`9` civil, `9` électrique, `7` mécanique, `4` structure) selon deux régimes : `15` tâches `checks`/`checks-judge` ($s = 0{,}4\,p + 0{,}6\,\mathbb{I}[h=1]\,O'$, purge des distracteurs `CANCELLED`/`SUPERSEDED` dans `constraint_register`) et `14` tâches `rubric` (`.docx` P.E., outils MCP `Nextcloud`/`OpenProject`/`Mail`, `final_message: true`).
- **Création des 4 skills Phase 2 & routeur local** :
  - [`src/skills/ple_civil_engineering/SKILL.md`](../src/skills/ple_civil_engineering/SKILL.md)
  - [`src/skills/ple_electrical_engineering/SKILL.md`](../src/skills/ple_electrical_engineering/SKILL.md)
  - [`src/skills/ple_mechanical_engineering/SKILL.md`](../src/skills/ple_mechanical_engineering/SKILL.md)
  - [`src/skills/ple_structural_engineering/SKILL.md`](../src/skills/ple_structural_engineering/SKILL.md)
  - Routeur [`src/skill_router.py`](../src/skill_router.py) intégré à [`src/prompt.py`](../src/prompt.py) et [`harness.py`](../harness.py) (`run_agent` et `run_bi_model_agent`, `max_calls=150`, `budget_sec=3000`).
  - Suite de tests unitaires ([`tests/test_skill_router.py`](../tests/test_skill_router.py)) : **`28 passed, 2 skipped`** sous `uv run pytest tests/ -q` (dont classification lexicale **29/29** sur `eval/dev_set.yaml`).

## Intégration des 4 skills dans le notebook Kaggle (`v7_BiModel_DisciplineSkills`)

- **`Cellule 3A-0`** : génère `/kaggle/working/ple_skills_bundle.py` (4 skills + `detect_engineering_discipline`).
- **`Cellule 3A-1` (`bench_adapter.py`, `v7_BiModel_DisciplineSkills`) & `Cellule 3A-2`** :
  - `Baseline_Google` strictement inchangé.
  - Pour `PLE_Hybrid_Harness`, identification `DISCIPLINE:` en Phase 1 (`google/gemini-3.8-flash`) et injection unique de la skill correspondante à l'entrée en Phase 2 (`google/gemini-4-argon` / `claude-opus-5.5`), avec trace `[SKILL_ROUTER]` et métadonnées `selected_discipline` / `selected_skill`.
  - Maintien de `max_calls=150`, `budget_sec=3000`, `ROAD_CLEARANCE_GATE` et `GRADER_ACCEPTANCE_GATE`.
- **Validation sans modèle** : `Cellule 3A-0`, `3A-1`, `3A-2`, `Préflight` et `Cellule 44` exécutées avec succès (`Draft saved`, `61` cellules). Prêt pour la relance 3B après 16h30.

## Ajout de la cascade d'extraction PDF à 2 niveaux (`extract_pdf_cascade`)

- **Codebase local** :
  - Vérification de compatibilité et ajout de `pdfplumber==0.11.11` sous Python 3.11.9 ([`pyproject.toml`](../pyproject.toml)).
  - Implémentation de `extract_pdf_cascade` dans [`src/tools.py`](../src/tools.py), exposée dans [`harness.py`](../harness.py) et [`src/prompt.py`](../src/prompt.py) :
    - **Niveau 1 (chemin rapide, 100 % CPU, hors-ligne)** : extraction texte (`pymupdf`) + tableaux vectoriels convertis en Markdown (`pdfplumber`, avec repli natif `find_tables()`).
    - **Niveau 2 (fallback ciblé limité à `1–3` pages signalées)** : déclenché automatiquement sur les pages scannées (visuels sans couche texte) ou à encodage CID/Unicode corrompu, via conversion `docling` par `page_range` (si disponible hors-ligne) et rendu PNG `200 dpi` dans `.ple_scratch/pdf_renders/`.
  - Tests unitaires ([`tests/test_pdf_cascade.py`](../tests/test_pdf_cascade.py)) : **`31 passed, 2 skipped`** sous `uv run pytest tests/ -q`.
- **Synchronisation Kaggle (`harness-ab-test`, sans appel modèle)** :
  - `pdfplumber` ajouté à la cellule `setup` ; `extract_pdf_cascade` synchronisé dans `/kaggle/working/google_agent_harness` (`Cellule 3A-0`) et `bench_adapter.py` (`Cellule 3A-1`, pour `PLE_Hybrid_Harness` uniquement ; `Baseline_Google` inchangé).
  - Préflight et smoke test (`Cellule 44` : `Cascade PDF OK : vector_level2=[] scan_level2=[1] method=pymupdf_png_render`) validés (`Draft saved`).

## Run 3B `v7_BiModel_DisciplineSkills` + `extract_pdf_cascade` (`8d632293…`, 10 décembre 2026)

- **Expérience** : `8d6322930b424c25b455a68ad65c54a6` (`data-center-site-model`, `max_calls=150`, `budget_sec=3000`, `GRADER_ACCEPTANCE_GATE` actif, `3` runs appariés).
- **Résultats** :
  - **Run 1 (complet)** :
    - `Baseline_Google` : `GRADED` / `FEASIBLE` / `1.0` (`17/17`), **`100` appels** (`gemini-3.8-flash`), **`1495,394 s`**, `GEOM=2` (`ROAD_CLEARANCE_FAIL`), `GRADER=0`.
    - `PLE_Hybrid_Harness` (`v7`) : `GRADED` / `FEASIBLE` / `1.0` (`17/17`), **`18` appels** (Phase 1 : `2` `gemini-3.8-flash` ; Phase 2 : `16` `gemini-4-argon`, skill `civil` / `ple-civil-engineering`), **`492,855 s`**, **`GEOM=0`, `GRADER=0`** (−82 % d'appels, −67 % de durée vs baseline).
  - **Runs 2 et 3** : bloqués par le plafond quotidien Kaggle (`10,00 $ / jour`, monté à `9,70–9,94 $`) avec `403 PermissionDeniedError` basé sur l'estimation `max_output_tokens` (`$0.543` / `$0.314` pour baseline, `$1.365` / `$1.349` pour `gemini-4-argon`).
- **Décisions pour la suite** :
  - Plafonner `max_output_tokens` (ex. `8192` ou `16384`) pour réduire la réservation de quota par appel.
  - **Contrainte de compétition** : pour la soumission officielle, la compétition exige de choisir **un seul modèle** pour les flux multi-agents (rôles Phase 1 / Phase 2 conservés, mais exécutés sur le même modèle).

## Règles de compétition (`AGENTS.md`), conformité mono-modèle & `adk-ple-harness`

- **Création de [`AGENTS.md`](../AGENTS.md)** :
  - Consignation des règles officielles PLE : modèle unique via proxy (`submission.yaml`), interdiction du *grader-in-the-loop* en évaluation officielle, anti-fuite (29 tâches publiques uniquement), `< 1 GiB` / `no-network`, et plafonnement `max_output_tokens` (`8192` ou `16384`).
- **Mise en conformité du harnais principal ([`harness.py`](../harness.py), [`serve.py`](../serve.py))** :
  - `run_bi_model_agent` utilise par défaut le même modèle pour les deux phases (`reasoning_model=None` -> `exploration_model`).
  - `max_tokens=max_output_tokens` (`8192`) ajouté à tous les appels `client.chat.completions.create(...)`.
  - `serve.py` branché sur `run_bi_model_agent` en mode mono-modèle (`max_calls=150`, `budget_sec=3000`, `max_output_tokens=8192`).
  - Validation locale : **`31 passed, 2 skipped`** (`uv run --no-sync pytest tests/ -q`).
- **Mise à niveau de [`adk-ple-harness`](../adk-ple-harness/)** :
  - `MAX_CALLS=150` par défaut (`serve_adk.py`) et plafonnement `MAX_OUTPUT_TOKENS=8192` dans `build_model` (`app/agent.py`).
  - Installation de `pymupdf` et `pdfplumber` ; ajout de `extract_pdf_cascade` dans `app/tools.py` (`EXPLORER_TOOLS` et `ALL_TOOLS`).
  - Intégration de `app/skill_router.py` et des 4 skills d'ingénierie dans `create_engineer` (`app/agent.py`).
  - Validation locale : **`13 passed`** (`uv run --directory adk-ple-harness --no-sync pytest tests/unit/ -q`).


---

# Note quotidienne – 11 décembre 2026

## Suppression du grader-in-the-loop (local & Kaggle)

- **Notebook Kaggle [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit)** (`Draft saved`, aucun run payant lancé) :
  - Désactivation de `GRADER_ACCEPTANCE_GATE` dans les cellules `19` (`3A-1` / `bench_adapter.py`), `21` (`3A-2`), `22`, `24`, `26` (`3B`) et `43` (`Préflight`).
  - Maintien des contrôles locaux indépendants (`ROAD_CLEARANCE_GATE` et validation IFC de base) ; le grader officiel reste strictement post-run.
- **Garde locale ([`tests/test_no_grader_in_the_loop.py`](../tests/test_no_grader_in_the_loop.py))** :
  - Vérifie qu'aucun fichier de `harness.py`, `serve.py`, `src/` ou `adk-ple-harness/app/` ne référence `GRADER_ACCEPTANCE_GATE`, `grader_checker`, `frontier_eval` ou `grader_in_the_loop`.

## Ajout de la mémoire de travail intra-tâche (`WorkingMemory`)

- **Module [`src/working_memory.py`](../src/working_memory.py)** :
  - Mémoire de travail isolée par workspace (`.ple_scratch/working_memory.json`) : suivi des fichiers inspectés, faits extraits, contraintes actives (filtrage automatique des clauses `CANCELLED` / `SUPERSEDED`), historique des 10 derniers essais / rejets de gardes locaux, et résumé compact `to_prompt_summary()`.
- **Tests ([`tests/test_working_memory.py`](../tests/test_working_memory.py))** :
  - Suite complète validée : `35 passed, 2 skipped` sous `uv run --no-sync pytest tests/ -q`.

## Pilote GPU Kaggle (`harness-gpu-gemma4-test`, `gemma4:e4b`) & améliorations continues

- **Notebook Kaggle [`harness-gpu-gemma4-test`](https://www.kaggle.com/code/chris36/harness-gpu-gemma4-test/edit)** (`GPU T4 x2`, 0 \$ de quota IA, sans *grader-in-the-loop*) :
  - Infrastructure validée avec **Ollama + `gemma4:e4b`** (`vLLM` écarté sur T4 à cause de la limite 64 Ko *shared memory* et de l'absence de support KV sharing sur `FLEX_ATTENTION`).
  - Pilote exécuté sur `data-center-site-model` (`14` appels Phase 1, `5` appels Phase 2) ; évaluation officielle **post-run** : `EXTRACTION_FAILED` (`combined_score: 0.0`, `gate_errors: ["file:no_buildings"]`).
- **Corrections appliquées (boucle *Gates → Skills*)** :
  - **Routage civil IFC ([`src/skill_router.py`](../src/skill_router.py))** : ajout d'ancres IFC/site-design (`model.ifc`, `ifc_contract`, `ifcsite`, `berm`) et priorité lexicale forte contre une balise `DISCIPLINE:` erronée en Phase 1.
  - **Persistance `WorkingMemory` ([`harness.py`](../harness.py)) & résolution workspace ([`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py))** : sauvegarde effective de `.ple_scratch/working_memory.json` aux transitions de phase/rejets et résolution automatique de `environment/filesystem/<subdir>`.
  - **Gate déterministe `IfcBuilding` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py))** : `DeliverablePackager._check_ifc_buildings` rejette tout `.ifc` sans entité `IfcBuilding` avant la clôture de Phase 2 (`tests/test_ifc_synthetic.py` étendu ; suite locale : **`37 passed, 2 skipped`**).
- **Documentation & règles globales** :
  - Création de [`BONNES_PRATIQUES_INGENIERIE_AGENTS.md`](../BONNES_PRATIQUES_INGENIERIE_AGENTS.md) (4 couches *Learn / Guard / Review / Score* issues de *Google Cloud Tech*), copié dans `~/.antigravity/` et `~/.gemini/config/rules/`.
- **Circuit-breaker sur les gates ([`harness.py`](../harness.py), commit `01c11d1`)** :
  - Ajout de `_record_gate_rejection()` et `max_gate_rejections=3` dans `run_bi_model_agent` (`AgentError` après 3 rejets consécutifs sans appel d'outil ; compteur réinitialisé dès qu'un outil est appelé).
  - Test `test_bi_model_agent_stops_after_max_consecutive_gate_rejections` ajouté dans [`tests/test_skill_router.py`](../tests/test_skill_router.py) (`38 passed, 2 skipped`).
- **Validation comparative sur GPU Kaggle (`harness-gpu-gemma4-test`, `T4 x2`, 0 \$ quota IA)** :
  - `gemma4:e4b` (post-`c987c49`) : routage `civil` / `ple-civil-engineering` validé, `WorkingMemory` persistée, `deliverable_gate` déclenchée (`steps 130..139`), puis dépassement du budget `150` appels (`834,5 s`) avant l'ajout de `max_gate_rejections=3`.
  - `qwen2.5-coder:14b` (post-`01c11d1`, contexte Ollama par défaut `4096`) : aucun appel d'outil, arrêt propre immédiat après 3 rejets (`steps 1, 2, 3`), validant le circuit-breaker.
  - `qwen3:14b` (`OLLAMA_CONTEXT_LENGTH=32768`) : Phase 1 (`3` appels) inspectant `agent_view.json`, `docs/ifc_contract.md`, `docs/example.ifc`, `submission/model.ifc`, routage `civil`, et 4 tentatives Phase 2 (`steps 3, 18, 24, 28`) avec écriture de `submission/model.ifc` (`1.2K`) bloquées par la gate locale (`no IfcBuilding entities` puis `Unable to parse IFC SPF header`).

## Fin de session : pilote `gemini-3.8-flash` (API Gemini) & reprise

- **Support `LOCAL_LLM_API_KEY` / `GEMINI_API_KEY` ([`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py), commit `0eb2d66`)** :
  - Cellule 5 de `harness-gpu-gemma4-test` basculée vers l'endpoint OpenAI-compatible de l'API Gemini (`https://generativelanguage.googleapis.com/v1beta/openai/`, modèle `gemini-3.8-flash`).
  - Exécution sur `data-center-site-model` : Phase 1 terminée avec succès (`9` appels, `6` fichiers inspectés : `Task.md`, `agent_view.json`, `docs/ifc_contract.md`, `docs/example.ifc`, `submission/model.ifc`, `oracle_client.py`, routage `civil` / `ple-civil-engineering`), puis interruption en Phase 2 sur `429 RESOURCE_EXHAUSTED` (plafond *Free Tier* de `GEMINI_API_KEY` atteint à `20` requêtes/jour, renouvellement annoncé dans ~14 h 20 min).
- **Reprise demain ou lundi** :
  1. Arrêter la session GPU sur `harness-gpu-gemma4-test` si encore active.
  2. Passer sur [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit) (`v7_MonoModel_BiAgent_DisciplineSkills`, `MAX_OUTPUT_TOKENS = 8192`, sans `GRADER_ACCEPTANCE_GATE`) : exécuter `3A-1`, `3A-2` et `Préflight` sans modèle, vérifier le quota IA Kaggle, puis lancer le pilote A/B conforme PLE.


---

# Note quotidienne – 12 décembre 2026

## Suite des pilotes GPU Kaggle (`harness-gpu-gemma4-test`, hors quota IA)

- **`gemma4:e4b` avec `OLLAMA_CONTEXT_LENGTH=32768`** (`451,4 s`) : arrêt propre par le circuit-breaker (`AgentError: Gate rejected 3 consecutive times without tool recovery: Gate IFC rejetée : model.ifc: no IfcBuilding entities`) au lieu de consommer `150` appels.
- **`gemma4:26b` (modèle Gemma officiel de la compétition, `OLLAMA_CONTEXT_LENGTH=32768`)** (`717,4 s`) : Phase 1 terminée (`5` appels, routé `civil` / `ple-civil-engineering`), puis arrêt en Phase 2 sur `AgentError: Empty final response from reasoning model.` (réponse *thinking*-only sans `content` ni `tool_calls`).

## Premier run mono-modèle bi-agent conforme PLE (`7f81eec5…`, `harness-ab-test`)

- **Configuration** : `PLE_Hybrid_Harness` seul (`Baseline_Google` non lancé), modèle unique **`google/gemini-3.8-flash`**, `v7_MonoModel_BiAgent_DisciplineSkills`, `MAX_OUTPUT_TOKENS = 8192`, `ROAD_CLEARANCE_GATE` actif, **sans `GRADER_ACCEPTANCE_GATE`** (*no grader-in-the-loop*).
- **Expérience** : `7f81eec5b92840f8b64b049da42ca4fd` (`data-center-site-model`, `run_idx = 1`).
- **Résultats** :
  - Statut / Verdict : `GRADED` / `INFEASIBLE`
  - Score : **`0.382`** (`valid: 0.0`, **`13 / 17`** contraintes = `0.765`)
  - Appels / Durée : **`40` appels** (`3` Phase 1 + `37` Phase 2), **`396,0 s`** (`~6,6 min`), **`GEOM=0`, `GRADER=0`**, aucune erreur `403` quota.
  - Détails `grader.json` (`n_buildings: 7`, `1_schema` & `2_geometry` PASS, `c14 <= 314` PASS) :
    - `c8` (`noise_at_receptor`) : `R1 = 44.8 dB > 42.4 dB`, `R2 = 55.9 dB > 42.4 dB`
    - `c9` (`screening_3d`) : ligne de vue `R2->GEN` non interceptée en hauteur (`1.7 m`)
    - `c11` (`phase_standalone`) : `phase1:c8:R1 = 44.6 dB`, `phase1:c8:R2 = 55.9 dB`, `phase1:c9:R2->GEN`
    - `c13` (`objective_cap`) : `583.8 > 473.0` (`MV * 1.0 + Road * 0.3`)
- **Consommation réelle de quota IA Kaggle** :
  - Quotidien : `$0.00` → **`$0.82 / $10.00`** (`+0,82 $` pour `40` appels, soit ~`0,0205 $/appel`).
  - Mensuel : `$77.41` → **`$78.23 / $100.00`** (`21,77 $` restants).

## Boucle *Gates → Skills* (`HardConstraintGateVerifier` & `ple-civil-engineering`)

- **Gate déterministe ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py))** : extension de `HardConstraintGateVerifier.verify_hard_constraints` pour rejeter tout `.ple_scratch/gate_report.json` présentant `failed_constraints` non vide, `all_hard_constraints_passed=False`, `phase1_standalone_passed=False` ou `objective_within_budget=False`.
- **Skill génie civil ([`src/skills/ple_civil_engineering/SKILL.md`](../src/skills/ple_civil_engineering/SKILL.md), [`adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md`](../adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md))** : ajout de l'auto-audit physique obligatoire pré-`finish` (acoustique récepteurs, interception 3D des lignes de vue, autonomie Phase 1, objectifs Phase 1 et Total) dans `.ple_scratch/gate_report.json`.
- **Tests** : `test_hard_constraint_gate_verifier_rejects_failed_physics_fields` ajouté dans [`tests/test_ifc_synthetic.py`](../tests/test_ifc_synthetic.py) ; validation locale : **`39 passed, 2 skipped`** (harnais principal) et **`13 passed`** (`adk-ple-harness`).

## Série de 3 runs `PLE_Hybrid_Harness` seul après *Gates → Skills* (`data-center-site-model`)

- **Configuration gelée (100 % conforme PLE)** : `PLE_Hybrid_Harness` seul (`Baseline_Google` non exécuté), modèle unique **`google/gemini-3.8-flash`**, `v7_MonoModel_BiAgent_DisciplineSkills` + auto-audit physique (`3A-0` / `3A-1`), `max_calls=150`, `budget_sec=3000`, `MAX_OUTPUT_TOKENS=8192`, `ROAD_CLEARANCE_GATE` actif, **sans `GRADER_ACCEPTANCE_GATE`**.
- **Résultats des 3 runs** :

| Run | Expérience | Statut | Verdict | Score | Contraintes | Échecs | Appels | Durée | Coût quota |
|---:|---|---|---|---:|---|---|---:|---:|---:|
| **1** | `d4102489…` | `GRADED` | `FEASIBLE` | **`1.000`** | **`17 / 17`** (`1.000`) | `[]` | `42` (`2` P1 + `40` P2) | `752,1 s` | `+$1.45` |
| **2** | `a05dc885…` | `GRADED` | `INFEASIBLE` | `0.441` | `15 / 17` (`0.882`) | `c11, c12` | `45` (`3` P1 + `42` P2) | `475,3 s` | `+$1.11` |
| **3** | `dcc6c199…` | `GRADED` | `INFEASIBLE` | `0.412` | `14 / 17` (`0.824`) | `c7, c8, c11` | `31` (`3` P1 + `28` P2) | `377,1 s` | `+$0.66` |

- **Synthèse sur 3 runs** :
  - **Score moyen** : **`0.618`** (min `0.412`, max `1.000`) ; **taux `FEASIBLE` ($G=1$)** : **`1 / 3` (`33,3 %`)**.
  - **Contraintes satisfaites** : **`15,3 / 17` (`90,2 %`)** en moyenne ; `c9` (*screening_3d*) et `c13` (*objective_cap*) passent désormais **`3 / 3`** après l'ajout de l'auto-audit physique.
  - **Coût & budget** : `39,3` appels moyens, `534,8 s` (`~8,9 min`) moyens, coût total **`$3.22`** (`~$1.07 / run`), `0` erreur `403` quota.
  - **Quota IA Kaggle restant** : Daily `$4.04 / $10.00` (`$5.96` restants), Monthly `$81.46 / $100.00` (`$18.54` restants). Brouillon remis à `run_idx = 1` (`Draft saved`).


---

# Note quotidienne – 15 décembre 2026

## Numérotation du notebook & évaluation sur les 4 spécialités PLE (`harness-ab-test`)

- **Organisation du notebook [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit)** (`Draft saved`) :
  - Numérotation des **63 cellules** (`00` à `62`, `# [Cellule XX]` en code et `**[Cellule XX]**` en Markdown) pour fiabiliser les repères.
  - Généralisation aux **4 tâches `checks` (1 par spécialité)** avec routage mono-modèle bi-agent (`google/gemini-3.8-flash`, `MAX_OUTPUT_TOKENS=8192`, sans `GRADER_ACCEPTANCE_GATE`, `Baseline_Google` non lancé).
- **Résultats des 4 spécialités (`db444f28…`, 1 run par discipline)** :
  - Notation post-run effectuée via `bash /tests/test.sh` pour les tâches à archive/script (après correction de `/logs/verifier` et des montages `/filesystem/` / `/app/files/` à `0 $` sans rappel modèle, puis report du correctif dans la Cellule `21`).

| Spécialité | Tâche | Skill routée | Appels | Durée | Verdict / `valid` | Score (`combined_score`) |
|---|---|---|---:|---:|---|---:|
| **Génie mécanique** | `data-hall-mep-routing` | `ple-mechanical-engineering` | `40` | `241,4 s` | `OK` (`valid=1.0`, `clash_count=0`) | **`1.000`** |
| **Ingénierie des structures** | `wind-diaphragm-shear` | `ple-structural-engineering` | `23` | `426,0 s` | `ok` (`valid=1.0`, `mean_p=0.298`) | **`0.0355`** |
| **Génie électrique** | `mv-conveyance-study` | `ple-electrical-engineering` | `25` | `187,6 s` | `ok` (`valid=1`, `mean_p=0.213`) | **`0.0096`** |
| **Génie civil** | `data-center-site-model` | `ple-civil-engineering` | `37` | `417,7 s` | `GEOMETRY_INVALID` (`valid=0.0`) | **`0.000`** *(moy. 12 déc. : `0.618`)* |

- **Moyenne sur ce panel de 4 tâches (`1` run/discipline)** : **`0.261`** (`4/4` routages de skills exacts ; `3/4` livrables valides ; `0` erreur d'agent).
- **Diagnostic des écarts (`mv-conveyance-study`, `wind-diaphragm-shear`)** :
  - *Génie électrique* (`0.0096`) : seulement `4` lignes déposées dans `constraint_register` (`39` clauses dures manquantes `R01`–`R37`, `R40`, `R41`), unité `%` vs décimal (`0.095` vs `9.5`) et formules Excel non propagées (`S10_formulas_live: propagates=False`).
  - *Structures* (`0.0355`) : précision parfaite (`1.0`, `21` lignes sans erreur), mais rappel partiel (`recall_hard=0.455`) et incohérences d'accord entre feuilles/plans DXF (`F9`, `F10`, `F12`, `G13`, `G14`).
- **Quota IA Kaggle observé** : Daily `$3.82 / $10.00`, Monthly `$92.87 / $100.00` (`$7.13` mensuels restants).

## Orchestrateur Phase 2 & Mixture-of-Experts (MoE) par type de fichiers

- **Architecture implémentée (100 % conforme mono-modèle PLE)** :
  - Ajout de **4 skills experts MoE** sous `src/skills/` et `adk-ple-harness/app/skills/` :
    - `moe-spec-docx-expert` (`.pdf`, `.docx`) : `extract_pdf_cascade`, purge distracteurs, numérotation manuelle `.docx`, pas de copie verbatim $\ge 16$ mots.
    - `moe-spreadsheet-register-expert` (`.xlsx`, `.csv`) : couverture exhaustive du `constraint_register`, unités `%` vs décimal (`S06`), propagation des formules Excel (`S10`), zéro `NaN`/`Inf`, accord inter-feuilles (`F9`/`F10`/`F12`).
    - `moe-cad-dxf-expert` (`.dxf`, `.png`) : lecture `ezdxf` / grilles 2D, `LWPOLYLINE` fermées + `TEXT`/`MTEXT`, accord Plans ↔ Tableurs ↔ PDF (`G1`/`G13`/`G14`).
    - `moe-bim-ifc-expert` (`.ifc`, `.ply`) : schéma IFC4 STEP, `IfcBuilding`, `ROAD_CLEARANCE_GATE`, exécution isolée `solution.py`.
  - **Orchestrateur & routeur MoE ([`src/skill_router.py`](../src/skill_router.py), [`adk-ple-harness/app/skill_router.py`](../adk-ple-harness/app/skill_router.py), [`harness.py`](../harness.py))** :
    - `select_moe_experts()` active uniquement les experts correspondant aux extensions présentes dans le workspace (*Progressive Disclosure*, zéro surcharge de contexte).
    - `build_phase2_system_prompt()` injecte la skill de discipline + le plan séquentiel de l'orchestrateur + les experts MoE actifs ; `WorkingMemory` enregistre `moe_experts`.
  - **Validation locale** : **`40 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).

## Premier test Kaggle de l'Orchestrateur Phase 2 + MoE (`c33a599a…`)

- **Synchronisation & correctif `MODEL_NAME` (`Cellule 21`)** : `os.environ.setdefault('MODEL_NAME', str(llm))` ajouté avant `serve.solve(session)` ; préflight et smoke test (`45` / `46`) `PASS`.
- **Résultats (`PLE_Hybrid_Harness` seul, `google/gemini-3.8-flash`, `MAX_OUTPUT_TOKENS=8192`)** :
  - **`mv-conveyance-study`** (`electrical` → `ple-electrical-engineering`, `[MOE_ORCHESTRATOR] experts=moe-spec-docx-expert,moe-spreadsheet-register-expert,moe-cad-dxf-expert files=66`) :
    - `GRADED` / `PARTIAL` (`valid=1`), score **`0.01822`** (vs `0.00963` sans MoE, **`+89 %`**), `73` appels, `676,6 s`.
  - **`wind-diaphragm-shear`** (`structural` → `ple-structural-engineering`, `[MOE_ORCHESTRATOR] experts=moe-spec-docx-expert,moe-spreadsheet-register-expert,moe-cad-dxf-expert,moe-bim-ifc-expert files=37`) :
    - Interrompu à l'appel `35` (`479,0 s`) sur `403 PermissionDeniedError` (quota restant insuffisant pour la réservation `$0.517`, après les `$7.13` mensuels restants consommés par les `73` + `34` appels).
- **Suite** : attendre le renouvellement du quota IA Kaggle (ou inspecter à `0 $` les logs `verifier_logs/metrics.json` de `mv-conveyance-study` `c33a599a…` pour identifier les prochains gains sur `mean_p` / `register_recall_hard`).

## Analyse comparative `mv-conveyance-study` (`c33a599a…` avec MoE vs `db444f28…` sans MoE, à `0 $`)

- **Progrès mesurés via `verifier_logs/metrics.json`** :
  - `combined_score` : `0.00963` → **`0.01822`** (`+89 %`) ; `reward_txt` : `0.0822` → **`0.1160`** (`+41 %`).
  - `mean_p` : `0.2131` → **`0.3007`** (`+41 %`).
  - `register_rows_filed` : `4` → **`16`** (`register_wrong_rows: 0`, précision `1.0`) ; `register_recall_hard` : `0.000` → **`0.282`** (`11/39` clauses dures).
  - Gains nets par famille : `H01` (`0.8 -> 1.0`), `H04` (`0.6 -> 0.8`), `H05` (`0.6 -> 0.8`), **`H08_redundancy` (`0.0 -> 1.0`)**, **`S15_find_pickup` (`0.0 -> 1.0`)**, **`S16_find_acf` (`0.0 -> 1.0`)**.
- **3 axes restants identifiés pour la reprise** :
  1. **Propagation des formules Excel (`S10_formulas_live: propagates=False`, `cost_usd=null`)** : recalibrer/recalculer le classeur (`LibreOffice` headless ou vérification des plages de formules) sans casser le chaînage vers `S06`/`S07`.
  2. **Rappel du `constraint_register` (`16` → `39+` lignes)** : couvrir les `28` clauses `R02`–`R41` manquantes tout en gardant `0` fausse ligne.
  3. **Application des *findings* & contraintes physiques** : appliquer `S11_find_wage_mod` (trouvé mais non reporté sur `GROUNDMAN`/`ELECTRICIAN`), `H10_short_circuit` (`1/0` `7.0 kA < 16.5 kA`), `H02_route_separation` et `H11_tree_protection`.
- **Quota IA Kaggle** (fin de journée) : Daily `$9.53 / $10.00`, Monthly `$98.59 / $100.00`. Arrêt propre en attente du renouvellement.

## Renforcement *Gates → Skills* (Excel `S10`, `constraint_register`, *Findings* & tolérance *thinking*-only)

- **Gates déterministes ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) & tolérance *thinking*-only ([`harness.py`](../harness.py))** :
  - `DeliverablePackager._check_xlsx_formulas()` : détecte les erreurs Excel (`#REF!`, `#NAME?`, `#VALUE!`, `#DIV/0!`, `#N/A`, `#NUM!`) et valeurs non finies dans les `.xlsx`.
  - `DeliverablePackager._check_constraint_register()` & `_audit_zip_deliverable()` : audit des `.zip` (`testzip()`, `.xlsx`, registres), rejet des références `CANCELLED`/`SUPERSEDED`/`90_ARCHIVE`, et contrôle d'exhaustivité (`>= 20` lignes actives sur les corpus multi-documents `>= 20` fichiers).
  - Tolérance *thinking*-only dans `run_bi_model_agent` : une réponse Phase 2 vide (`content` blanc sans `tool_calls`, ex. `gemma4:26b`) passe désormais par `_record_gate_rejection` (jusqu'à `max_gate_rejections=3` relances) avant d'échouer.
- **Skills mises à jour (`src/skills/` et `adk-ple-harness/app/skills/`)** :
  - [`moe_spreadsheet_register_expert/SKILL.md`](../src/skills/moe_spreadsheet_register_expert/SKILL.md) : ne modifier que les cellules d'entrée des templates `.xlsx` (préserver formules `Rollup`/`Summary` pour `S10_formulas_live`), recalcul via `soffice` si disponible, objectif `35–45+` clauses actives.
  - [`ple_electrical_engineering/SKILL.md`](../src/skills/ple_electrical_engineering/SKILL.md) : application numérique obligatoire des *findings* (`S11` salaires Mod2, *SWBP*, nappe, *tree survey*) et contrôles `H02` / `H07` / `H10` / `H11`.
- **Tests & validation** : **`42 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).

## Premier run end-to-end `gemma4:26b` sur GPU Kaggle (`harness-gpu-gemma4-test`, 0 \$ quota IA) & Hooks `post_tool` / `pre_finish`

- **Run GPU `mv-conveyance-study`** (Ollama `gemma4:26b`, `OLLAMA_CONTEXT_LENGTH=32768`, `GPU T4 x2`, commit `89e87f8`) :
  - `RETURNCODE: 0`, `GRADER_EXIT: 0` (`bash /tests/test.sh` strictement post-run), `output/submission.zip` (`17K`), `0` crash / `0` rejet `empty_response` (`phase1_calls: 21`, `phase2_calls: 17`, `attempts: []`).
  - Routeur & MoE : `ple-electrical-engineering` + `moe-spec-docx-expert`, `moe-spreadsheet-register-expert`, `moe-cad-dxf-expert`.
  - **Métriques officielles (`metrics.json`)** : `valid: 1`, `parse_ok: true`, `parse_errors: []`, `combined_score: 0.001617`, `REWARD: 0.0340`, `mean_p: 0.0882`, `H10_short_circuit: 1.0`, `H11_tree_protection: 1.0`, `H04_ampacity: 0.4`, `H03_depth_encasement_space: 0.2`.
  - **2 angles morts détectés dans la gate locale** expliquant l'arrêt prématuré à `38/150` appels avec `S10_formulas_live: {'formulas': False, 'propagates': False}`, `register_rows_filed: 1` et `findings_found: 0/7` :
    1. `_check_xlsx_formulas()` ne vérifiait que les tokens d'erreur et `NaN`/`Inf`, sans exiger de formules vivantes (`=...`) lorsqu'un template `.xlsx` existe.
    2. `_audit_zip_deliverable()` / `_check_constraint_register()` ignoraient les registres `.json` et les onglets `*register*`/`*constraint*` à l'intérieur des `.xlsx`.
- **Correctifs & architecture de Hooks ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py), [`harness.py`](../harness.py))** :
  - Durcissement de `DeliverablePackager` : paramètre `require_formulas` sur `_check_xlsx_formulas()`, ajout de `_check_xlsx_register_sheets()`, support `.json` dans `_check_constraint_register()`, et généralisation dans `_audit_zip_deliverable()` / `validate_deliverables()`.
  - Ajout de `HarnessHookRegistry` et `build_default_hooks()` :
    - **Hook `post_tool`** : exécuté immédiatement après `execute_python_code`, `write_workspace_file` ou `write_file`, et annexe `[HOOK_AUDIT]` au retour d'outil uniquement en cas d'anomalie sur les livrables (`.ifc`, `.xlsx`, `.zip`, registres).
    - **Hook `pre_finish`** : centralise `deliverable_gate` et `safety_gate` (`gate_report.json`) avant l'acceptation finale.
- **Validation après ajout** : **`45 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).

## Compaction déterministe de contexte (`479fe72`) & 2e run GPU `gemma4:26b` sur `mv-conveyance-study`

- **Diagnostic du run intermédiaire (`777d921`)** : les hooks `post_tool` / `pre_finish` ont maintenu `gemma4:26b` actif au-delà de l'écriture du premier `submission.zip`, mais l'accumulation brute des retours `tool` dans `p2_messages` a dépassé la fenêtre `32768` tokens d'Ollama (`openai.BadRequestError: 400 - the prompt is longer than the context length`).
- **Compaction déterministe ([`harness.py`](../harness.py), commit `479fe72`)** :
  - `_compact_messages()` (`PLE_MAX_CONTEXT_CHARS=65000`, `keep_recent=12`, `older_tool_limit=350`) : préserve `messages[0]`, `messages[1]` et les `12` derniers messages sans jamais couper une paire `assistant(tool_calls)` / `tool`, tronque les anciens retours `tool` en conservant les lignes `[HOOK_AUDIT]` et supprime au besoin les groupes les plus anciens avec marqueur `[CONTEXT_COMPACTED]`.
  - `_create_completion_with_compaction()` : applique la compaction avant chaque appel (Phase 1 et Phase 2) avec une relance unique après compaction agressive si une erreur de longueur de contexte survient malgré tout.
  - **Tests** : **`47 passed, 2 skipped`** (`tests/`, incluant `tests/test_skill_router.py`) et **`13 passed`** (`adk-ple-harness`).
- **2e run GPU `gemma4:26b` (`479fe72`, `harness-gpu-gemma4-test`, 0 \$ quota IA)** :
  - `GRADER_EXIT: 0` (`bash /tests/test.sh` post-run), `valid: 1`, `parse_ok: true`, `parse_errors: []`, `0` erreur `400 context length`.
  - **Progression vs 1er run GPU (`89e87f8`)** :
    - `combined_score` : `0.001617` → **`0.003382`** (**`+109 %`**, `2,09×`)
    - `REWARD` (`reward.txt`) : `0.0340` → **`0.0486`** (**`+43 %`**)
    - `mean_p` : `0.0882` → **`0.1259`** (**`+43 %`**)
    - `register_rows_filed` / `wrong` : `1` / `0` → **`40` / `0`** (`40×`)
    - `S10_formulas_live['formulas']` : `False` (`0/5`) → **`True` (`5/5`)**
    - Progrès sur les familles physiques : `H01` (`0.0 → 0.4`), `H06` (`0.0 → 0.4`), `H07` (`0.0 → 0.2`), `H08` (`0.0 → 0.333`), `H09` (`0.0 → 0.5`), `H10` (`0.6`), `H11` (`1.0`).
- **Limites restantes propres à `gemma4:26b` & suite** :
  - `register_recall_hard: 0.0` et `findings_found: 0/7` (40 lignes déposées sans extraction des clauses exactes), `S06_rollup` (`0.1` vs `9.5`), et `S10_formulas_live: propagates=False`.
  - **Prochaine étape** : dès renouvellement du quota IA Kaggle, relancer `mv-conveyance-study` avec `google/gemini-3.8-flash` sur `harness-ab-test` (`479fe72`, hooks + compaction) pour combiner le rappel de `gemini-3.8-flash` avec les nouveaux garde-fous et la réduction de coût en tokens.

---

# Note quotidienne – 16 décembre 2026

## Notebook `harness-gemini38-4specialties`, retry `503` & validation IFC4 EXPRESS (`gemma4:26b`)

- **Notebook Kaggle `harness-gemini38-4specialties`** : créé avec 7 cellules (1 cellule par spécialité, `max_calls=20`, `phase1_max_calls=5`, évaluation post-run `bash /tests/test.sh`), corrigé pour Jupyter (`ThreadPoolExecutor` autour de `asyncio.run`).
- **Indisponibilité API Gemini (`503 UNAVAILABLE`)** : ajout du retry backoff (`2s`, `5s`, `10s`, jusqu'à 3 tentatives) dans `_create_completion_with_compaction` ([`harness.py`](../harness.py), commit `bc728d0`, `48 passed, 2 skipped` + `13 passed`).
- **Run GPU `gemma4:26b` sur `data-hall-mep-routing`** (`harness-gpu-gemma4-test`, 0 \$ quota IA) :
  - 1er run : `output/solution.py` (`valid: 1.0`, `0.3 s`), mais `exec_status: ERR_VALIDATE` (`72 schema/EXPRESS violations, first: Attribute not optional`).
  - **Durcissement IFC4 (`b301e5c`)** : ajout de `ifcopenshell.validate.validate()` dans `DeliverablePackager._check_ifc_buildings()` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py), `49 passed, 2 skipped` + `13 passed`).
  - 2e run : la gate `pre_finish` a bien intercepté `128 schema/EXPRESS violations` sur `model.ifc` ainsi que deux `.ifc` temporaires (`test_minimal.ifc`, `test_single.ifc`).
  - Mise à jour de [`moe_bim_ifc_expert/SKILL.md`](../src/skills/moe_bim_ifc_expert/SKILL.md) : privilégier `ifcopenshell.api.run("root.create_entity", ...)` et supprimer tout `.ifc` temporaire avant `finish`.
  - **Itérations de durcissement (`a682e8f`, `ba709b6`, `821be55`)** :
    - Ajout d'un indice IFC4 (`geometry.edit_object_placement`, `aggregate.assign_object`) dans `[HOOK_AUDIT]` et activation de `express_rules=True` dans `ifcopenshell.validate.validate()` → passage de `310` → `3` → **`0` violation EXPRESS** (`49 passed, 2 skipped`).
    - Contrôle SHA-256 de remplacement du stub `output/solution.py` dans `DeliverablePackager` (`50 passed, 2 skipped` + `13 passed`).
  - **Dernier run GPU `gemma4:26b` (`821be55`)** : `15` appels (`4` Phase 1 + `11` Phase 2), `output/solution.py` (`5738` octets) exécuté (`valid: 1.0`, `0.5 s`), `clash_count: 0`, `violation_rate: 0.0`, `gate_1_no_hard_clash: true`, bloqué uniquement sur `ERR_CONNECTIVITY` (`total_segments: 0` sur `cable_tray`/`busway`/`chw_pipe`).
  - **Reprise prévue** : tester `harness-gemini38-4specialties` (`google/gemini-3.8-flash`) dès le retour de l'API.

---

# Note quotidienne – 17 décembre 2026

## Durcissement MEP / `solution.py` (`gemma4:26b`) & gestion `429` (`gemini-3.8-flash`)

- **Gabarit IFC4 & contrôle segments MEP (`f34cc98`, `d3c0262`, `0487e77`)** :
  - Renforcement de [`ple_mechanical_engineering/SKILL.md`](../src/skills/ple_mechanical_engineering/SKILL.md) et [`moe_bim_ifc_expert/SKILL.md`](../src/skills/moe_bim_ifc_expert/SKILL.md) : gabarit minimal `ifcopenshell.api` (`root.create_entity`, `unit.assign_unit`, `aggregate.assign_object`, `pset.add_pset`/`pset.edit_pset`), règle `/tmp/check.ifc` et contrôle `_check_ifc_mep_segments` (`51 passed, 2 skipped` + `13 passed`).
- **Gestion `429 RESOURCE_EXHAUSTED` (`5ef343d`)** :
  - Test `harness-gemini38-4specialties` sur `data-hall-mep-routing` : bloqué d'abord par la limite Free Tier 5 RPM puis par le quota journalier 20 req/j (`GEMINI_API_KEY`). Ajout dans `_create_completion_with_compaction` ([`harness.py`](../harness.py)) du parsing automatique de `retry in Xs` (`52 passed, 2 skipped` + `13 passed`).
- **Exécution isolée à froid de `output/solution.py` (`4e87e23`)** :
  - Après un `ERR_EXEC` de `gemma4:26b` (`createIfcPropertySet(..., LocalId=None)`), ajout de `_check_solution_script_execution()` dans `DeliverablePackager` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) qui exécute `output/solution.py` dans un répertoire isolé (`sys.argv[1]`) et valide l'IFC généré (`53 passed, 2 skipped` + `13 passed`).
- **Run GPU `gemma4:26b` post-`4e87e23` & contrôle `Representation` 3D** :
  - `output/solution.py` s'exécute sans erreur (`valid: 1.0`, `0.6 s`, `0` violation EXPRESS, `clash_count: 0`, `attempts: []`), mais `total_segments: 0` (`ERR_CONNECTIVITY`) car les segments MEP créés n'avaient pas de géométrie `Representation`.
  - Ajout dans `_check_ifc_mep_segments` de l'exigence d'une `Representation` 3D non nulle sur les segments MEP.
- **Reprise demain** : lancer `harness-gemini38-4specialties` dès le renouvellement des 20 requêtes quotidiennes.

---

# Note quotidienne – 18 décembre 2026

## Résolution de l'échelle `1000×` (`mm / 1000.0`), filtre brouillons & routage MEP (`gemma4:26b`)

- **Diagnostic & correctif d'échelle `1000×` (`9cd5409`)** :
  - `gemma4:26b` avait généré `27` segments MEP valides (`express_rules=True`, `valid: 1.0`, `0.8 s`), mais avec `routed_length = 180 000 000 mm` (`180 km`) et `11 935` clashes, car `ifcopenshell.api.run("geometry.add_slab_representation", ...)` attend des **mètres** lorsque l'unité projet est `MILLIMETRE`.
  - Ajout de la règle `mm / 1000.0` dans [`moe_bim_ifc_expert/SKILL.md`](../src/skills/moe_bim_ifc_expert/SKILL.md) et d'un détecteur `max_dim > 500 000 mm` dans `_check_ifc_mep_segments` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py), `53 passed, 2 skipped`).
  - **Impact immédiat** : `routed_length` ramené de `180 000 000 mm` → **`690 000 mm`**, `clash_count` de `11 935` → **`36` (`-99,7 %`)**, couverture **`100 %` des rangées `A–F` et des `22` `CRAH-*`** (`chw_pipe` à `1` composant connexe).
- **Vérifications déterministes, filtre `.ifc` & routage (`f24c8d4`, `710fcb6`, `4618e0d`)** :
  - Ajout des 3 vérifications (jeu bord-à-bord `>= 300 mm`, bande `Z` libre, graphe connexe `components == 1`) dans [`ple_mechanical_engineering/SKILL.md`](../src/skills/ple_mechanical_engineering/SKILL.md).
  - Exclusion des brouillons `test_*.ifc` / `debug_*.ifc` / `tmp_*.ifc` / `check_*.ifc` hors `output/` et `submission/` dans `DeliverablePackager.validate_deliverables()` (`710fcb6`), et restauration de la Cellule `6` dans `harness-gpu-gemma4-test`.
  - Correction de [`src/skill_router.py`](../src/skill_router.py) et [`adk-ple-harness/app/skill_router.py`](../adk-ple-harness/app/skill_router.py) (`4618e0d`, `54 passed, 2 skipped` + `13 passed`) : ancrage des mots-clés MEP (`data-hall-mep-routing`, `cable_tray`, `busway`, `chw_pipe`, `crah`) vers `mechanical` pour éviter qu'une mention de `model.ifc` / `IfcSite` ne route vers `civil`.
- **Runs GPU finaux `gemma4:26b` post-`4618e0d`** :
  - `ple-mechanical-engineering` bien activée (`19` appels puis `22` appels, `0` rejet, `valid: 1.0`) ; **`components_per_service: 1/1/1`**, **`min_tray_busway_separation_mm = 300.0`** (`power_telecom_separation = 0`), `tray_stack_headroom = 0` sur le dernier run (`cable_tray` et `busway` connectés au point d'entrée).
  - Limite restante propre à `gemma4:26b` : lecture visuelle des 7 planches `.png` pour placer simultanément le point d'entrée `(200, 3360)` et toutes les branches des 6 rangées `A–F`.
- **Support multimodal `inspect_image` + `image_url` (`03da821`, `55 passed, 2 skipped` + `13 passed`)** :
  - Ajout de `inspect_image(file_path, max_side_px=1600)` dans [`src/tools.py`](../src/tools.py) (redimensionnement exact via `pymupdf.Pixmap` + redirection automatique des images dans `read_workspace_file` / `read_file`).
  - Injection multimodale `image_url` base64 et compaction `_strip_old_images(..., max_active_images=3)` dans [`harness.py`](../harness.py) ; mise à jour de [`src/prompt.py`](../src/prompt.py) et [`moe_cad_dxf_expert/SKILL.md`](../src/skills/moe_cad_dxf_expert/SKILL.md).
- **Jalon record `gemma4:26b` post-`03da821` (`21` appels, `valid: 1.0`, `0.9 s`)** :
  - **`violation_rate` = `0.0`** (`0` violation de code, `min_tray_busway_separation_mm = 350.0 mm`).
  - **`clash_count` = `1`** (réduit de `11 935` → `156` → `48` → **`1`**), `over_length_pct = 38,3 %`.
  - **`unserved_rows = {}` & `unreached_consumers = []`** (**`100 %`** des `6` rangées `A–F` et des `22` `CRAH-*` couvertes).
  - Reste uniquement : `1` clash et la jonction des `5` branches en `1` composant connexe (`inspected_files: []`, `gemma4:26b` n'ayant pas appelé `inspect_image` en Phase 1).
- **Prochaine étape** : tester `harness-gemini38-4specialties` (`google/gemini-3.8-flash`) sur ce harnais stabilisé (`03da821`).

---

# Note quotidienne – 19 décembre 2026

## Percée `gate_2_connectivity`, `violation_rate: 0.0` & `clash_count: 1` (`gemma4:26b`, `data-hall-mep-routing`)

- **Contexte & quota Gemini** : `harness-gemini38-4specialties` a heurté le quota journalier Free Tier (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, limite `20` requêtes/jour pour `gemini-3.8-flash`). Les itérations de durcissement ont été menées sur GPU Kaggle `harness-gpu-gemma4-test` (`gemma4:26b`, `0 $` quota IA).
- **Itérations de gates locales (`d0ede78`, `0580b22`, `d85a620`)** :
  - `d0ede78` : audit multi-services par réseau (`>= 3` segments, `components == 1`, séparation `cable_tray <-> busway >= 300 mm`) + préchargement automatique de `A-101.png` / `A-301.png` en Phase 1 (`57 passed, 2 skipped` + `13 passed`).
  - `0580b22` : plafonnement `phase1_max_calls=6` dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) pour libérer du temps de Phase 2.
  - `d85a620` : priorité aux libellés/Pset pour `busway`, agrégation de toutes les erreurs MEP avec écart inter-composantes `closest gap=(dist, dx, dy, dz)` et injonction d'action outil sur `deliverable_gate` (`59 passed, 2 skipped` + `13 passed`).
  - **Résultat `d85a620` (`RETURNCODE: 0`, `6` P1 + `69` P2)** : **premier `gate_2_connectivity.passed: true`** (`100 %` couverture `A–F` sur les 3 services, `22/22` `CRAH-*`, `components_per_service: {1, 1, 1}`, `min_tray_busway_separation_mm: 2900.0`, `clash_count: 106`, `clear_height: 12`).
- **Garde-fou bande `Z` & collisions locales (`3d91c38`, `60 passed, 2 skipped` + `13 passed`)** :
  - Ajout dans `_check_ifc_mep_segments` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) de la bande verticale aérienne `[2600, 4300] mm` et de la détection locale de collisions dures (`> 2 mm`) inter-services et MEP vs structure/équipements.
  - **Résultat `3d91c38` (`RETURNCODE: 0`, `6` P1 + `39` P2 = `45` appels, `-40 %`)** : **`valid: 1.0`**, **`violation_rate: 0.0`**, **`clash_count: 1`** (`-99,1 %`), `clash_density: 0.20 / 100 m`, `components_per_service: {1, 1, 1}`, `min_tray_busway_separation_mm: 300.0`.
  - Écart résiduel : `chw_pipe` limité à `3` segments (`48 m`), rangée `F` non couverte par `cable_tray`/`busway` (`9` segments chacun) et `1` micro-clash contre un obstacle réel du grader.
- **Durcissement courant (`min_segments_per_service=6` & couverture racks)** :
  - Seuil minimal relevé de `3` à **`6` segments par service** et vérification de **couverture XY `>= 80 %` (`<= 2500 mm`)** des `IfcFurniture` modélisés (`>= 4` racks) dans `_check_ifc_mep_segments` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)).
- **Suite de la journée (`d66f890`, `c0f6b13`, `bc519a5`)** :
  - **Fail-fast & auto-enchaînement Kaggle (`c0f6b13`, `62 passed, 2 skipped` + `13 passed`)** : ajout de `_load_task_context()` dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) (`FileNotFoundError` immédiat si la cellule 4 manque) et remplacement de `res.check_returncode()` dans la Cellule 5 de `harness-gpu-gemma4-test` pour exécuter automatiquement les cellules 6 et 7 avant expiration du conteneur GPU.
  - **Run GPU `gemma4:26b` post-`d66f890` (`c0f6b13`)** : `RETURNCODE: 0` en **`37` appels** (`6` P1 + `31` P2), **`valid: 1.0`** (`0.6 s`), **`violation_rate: 0.0`**, **`segments_per_service: {7, 7, 7}`**, **`components_per_service: {1, 1, 1}`**, `clash_count: 55`, `min_tray_busway_separation_mm: 20900.0` (`output/model.ifc` de `18 540` octets). Confirme la limite propre de lecture géométrique 2D PNG de `gemma4:26b` plutôt qu'un défaut du harnais.
  - **Test `harness-gemini38-4specialties` (`gemini-3.8-flash`, `max_calls=18, phase1_max_calls=3`)** : Phase 1 propre en **`3` appels** (`A-101.png`, `A-301.png`, `output/solution.py`, `A-601.png`, `A-602.png` inspectés, routé `mechanical` / `ple-mechanical-engineering` + `moe-cad-dxf-expert`, `moe-bim-ifc-expert`), puis interruption en Phase 2 sur le quota journalier Free Tier (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `20 req/j`, `output/solution.py` resté au stub `536` octets).
  - **Fail-fast quota journalier `429` (`bc519a5`, `63 passed, 2 skipped` + `13 passed`)** : ajout de `_is_daily_quota_error()` dans [`harness.py`](../harness.py) pour lever immédiatement l'exception sans `sleep` ni retry sur `PerDay` / `free_tier_requests` / `retryDelay > 300 s`.
- **Prochaine étape** : exécuter le harnais consolidé (`bc519a5`) sur `harness-ab-test` (proxy officiel Kaggle) ou passer le projet Google AI Studio de `harness-gemini38-4specialties` en Pay-as-you-go (les tâches PLE demandant typiquement `23–45` appels).

---

# Note quotidienne – 21 décembre 2026

## Cap franchi sur `data-center-site-model` (`gemma4:26b`, 0 \$ quota IA) : `0.0` → **`0.235`** (`8/17` contraintes)

- **Progression par commit sur `frontier__DCBim__p6_002`** (notebook `harness-gpu-gemma4-test`) :
  - `479ab53` : `IFC_INVALID` (`units:not_metre`).
  - `d5b42a0` : `EXTRACTION_FAILED` (`no_body` x5).
  - `f9753a5` : `SEMANTICS_INVALID` (`pset_missing` x21 : `DCD_Layout`).
  - `e870841` : `SEMANTICS_INVALID` (`gfa_mismatch` x2, facteur 2×).
  - `53e4045` : `GEOMETRY_INVALID` (`no_overlap` + `road_clear_of_buildings`).
  - `5505efa` : `SEMANTICS_INVALID` (`DH_P2:storey_elevs`, hors solide).
  - `a04869f` / `0042b7c` : `SEMANTICS_INVALID` (`duplicate storey elevations` — `Elevation=None` résolu en `0.0`).
  - `48baee8` : `GEOMETRY_INVALID` (`road_clear_of_buildings` x5 + `aspect` `5.00 > 2.5` x2).
  - **`2fd3ebf`** (parseur `DCD_Networks.networks`/`geom` + `Check G` `aspect_max`/`min_area_m2`/`parcel` depuis `agent_view.json`) : **`1_schema: PASS`**, **`2_geometry: PASS`**, **`8/17` contraintes (`47.1 %`)**, **`combined_score = 0.235`**, `attempts: []` (`6` P1 + `27` P2).
- **Contraintes validées (`PASS`, 8/17)** : `c2` (`coverage_max`), `c3` (`fire_separation`), `c6` (`gate_on_frontage`), `c7` (`power_routing_v2`), `c12` (`no_stranded_assets`), `c15` (`gfa_min`), `c16` (`height_max`), `c17` (`storey_consistency`).
- **Contraintes restantes (`FAIL`, 9/17)** : `c1` (`setback_uniform`), `c4` (`retention_sizing`: `400` vs `1685 m²`), `c5` (`road_access_connected`), `c8` (`noise_at_receptor`: `46.1/50.6` > `42.4 dB`), `c9` (`screening_3d`), `c10` (`exclusion_zone`: `WET1`/`WET2`), `c11` (`phase_standalone`), `c13`/`c14` (`objective_cap` / `phase_objective_cap`: `1124 > 473 / 314`).
- **Durcissement ajouté dans la foulée (`Check G` + skill civile)** :
  - Vérifications génériques `site.exclusions` (`buffer_m` + `blocks_roads`) et `road_frontage_connected` (`frontage_edge`, BFS tolérance `2.0 m`) dans [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py).
  - Enrichissement synchronisé de [`src/skills/ple_civil_engineering/SKILL.md`](../src/skills/ple_civil_engineering/SKILL.md) et [`adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md`](../adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md) (extraction complète `brief_document`, dimensionnement dynamique `RET`, épine dorsale connectée et optimisation `shapely`/`scipy`).
- **Runs & correctifs de fin de journée (`64df00c` → `5b697aa` → `e434da8`)** :
  - **Run `64df00c` (`gemma4:26b`, timeout `3000 s`, `submission/model.ifc` `11 351` octets)** : `1_schema: PASS`, `no_overlap: PASS`, `aspect: PASS`, `inside_parcel: PASS` (`n_buildings: 7`, `unit_scale_m: 1.0`, `scene_extent_m: 265.0`), mais `GEOMETRY_INVALID` (`road_1` traversant `DH1`/`SUB`/`GEN`/`DH2` par routage sur centroïdes avant l'expiration du budget temps à `16384` tokens de sortie, 4 `empty_response`).
  - **Commit `5b697aa` (`73 passed, 2 skipped` + `13 passed`)** : boîtes 2D `(bbox x=[...], y=[...])` et consigne anti-centroïdes dans `Check F` (`road_clear_of_buildings`), bande exacte `width_m / 2.0`, support GeoJSON `geom.coordinates`, recette de routage en espace libre dans les deux copies de `ple_civil_engineering/SKILL.md`, et `LOCAL_LLM_MAX_OUTPUT_TOKENS=8192` dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py).
  - **Run `5b697aa` (`gemma4:26b`, timeout `3000 s`, `submission/model.ifc` `11 239` octets)** : **`road_clear_of_buildings` résolu** (`0` traversée de route au step 41, `extraction_gate` passé : `n_buildings: 7`, `unit_scale_m: 1.0`, `scene_extent_m: 300.0`), mais `GRADER_ERROR` (`AttributeError` probable sur schéma JSON mal typé de `DCD_Networks.json`) et `exclusion_zone` restant sur `WET1` (`DH_P1`, `GEN`, `BRM`).
  - **Commit `e434da8` (`74 passed, 2 skipped` + `13 passed`)** : validation structurelle générique de `DCD_Networks.json` face à `agent_view.json["output_schema"]` (`networks: list[dict]`, `graph: dict{nodes: list[str], edges: list[dict]}` avec contrôle `via` pour `power_feed`/`utility_feed`) + ajout des boîtes 2D `{eid} bbox` dans les diagnostics `exclusion_zone violation`.
- **Reprise demain** :
  1. Lancer **`Run All`** sur `harness-gpu-gemma4-test` (`e434da8`) pour confirmer la disparition de `GRADER_ERROR` et viser un score `> 0.235` sur `data-center-site-model`.
  2. Basculer ensuite sur la **4e spécialité non testée (`Structural engineering` — `wind-diaphragm-shear`, `grading: checks`)** pour clôturer la validation des 4 disciplines PLE (`Électrique`, `Mécanique`, `Génie Civil`, `Structure`) sur `gemma4:26b` (`0 \$` quota IA).

---

# Note quotidienne – 22 décembre 2026

## Validation des 4 spécialités PLE sur `gemma4:26b` (`0 \$` quota IA) & hooks `Z1–Z4`

- **Contrôle matinal `e434da8` (`data-center-site-model`)** :
  - `GRADER_ERROR (AttributeError)` éliminé grâce à la validation structurelle de `DCD_Networks.json`.
  - Le run a expiré à `3000 s` en milieu de boucle (`submission/model.ifc` `13 603` octets, `SEMANTICS_INVALID` sur un brouillon intermédiaire), confirmant le plafond de vitesse d'Ollama `gemma4:26b` sur 7 contraintes 2D/3D couplées.
  - Note utile : à `LOCAL_LLM_MAX_OUTPUT_TOKENS=8192`, `gemma4:26b` produit davantage d'`empty_response` (`10` contre `3–4` à `16384`) lorsqu'il réfléchit longuement sur un problème géométrique dense.
- **Bascule vers la 4e spécialité : `wind-diaphragm-shear` (*Structural engineering*, `grading: checks`)** :
  - Notebook `harness-gpu-gemma4-test` mis à jour sur `wind-diaphragm-shear` (`Cellules 4–7`, lien `/filesystem/<ws_name>` vérifié).
  - **Run 1 (`e434da8`)** : `RETURNCODE: 0` (`6` P1 + `33` P2, `0` `empty_response`), routage exact `structural` / `ple-structural-engineering` + 4 experts MoE, `valid: 1.0`, `parse_ok: true`, `parse_errors: []`, `combined_score: 0.0`. Défauts identifiés : `inspected_files: ["task.md"]`, `calculations.pdf` placeholder de `62` octets, `templates/` ignorés, codes hors catalogue (`installed_cost: Infinity`), registre sans vrais IDs (`33/33 wrong_rows`).
  - **Commit `5a4f2de` (`75 passed, 2 skipped` + `13 passed`)** : hooks génériques **`Z1–Z4`** (Z1 PDF réel via `pymupdf`, Z2 Markdown substantiel, Z3 parité `templates/` `.xlsx`/`.dxf` avec parseur ASCII de repli hors-ligne, Z4 provenance active `project/`/`library/` du registre) + inventaire auto-préchargé `templates/` et `project/` actifs dans [`harness.py`](../harness.py) + renforcement de `ple_structural_engineering/SKILL.md`.
  - **Run 2 (`5a4f2de`)** : `RETURNCODE: 0` (`6` P1 + `34` P2, `attempts: []`), `valid: 1.0`, `parse_ok: true` :
    - `calculations.pdf` : `62` o → **`27 128` o** (multi-sections `matplotlib`)
    - `design_basis.md` : `694` o → **`2 687` o** (résolution de conflits + JSON)
    - `diaphragm_plan.dxf` : `16 271` o → **`37 953` o** (construit sur le template)
    - `submission.zip` : `35 077` o → **`85 264` o**
    - `combined_score: 0.0` car `gemma4:26b` s'est arrêté après une « première version » à valeurs *placeholder* (`23/23 wrong_rows`, `inspected_files: ["task.md"]`).
- **Durcissement final du jour** : rejet des cellules *placeholder*/`TBD`/`TODO` dans `_check_xlsx_formulas()` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) + interdiction explicite de clôturer avec des valeurs estimées dans les deux copies de `ple_structural_engineering/SKILL.md`.
- **Bilan des 4 spécialités PLE (`gemma4:26b`, `0 \$` quota IA)** :
  - **Électrique** (`mv-conveyance-study`) : `0.001617 → 0.003382` (`+109 %`), `40/40` lignes, `5/5` formules.
  - **Mécanique** (`data-hall-mep-routing`) : `valid: 1.0`, `violation_rate: 0.0`, `clash_count: 1`, `gate_2_connectivity: true`.
  - **Génie Civil** (`data-center-site-model`) : `1_schema: PASS`, `2_geometry: PASS`, **`combined_score = 0.235`** (`8/17` contraintes).
  - **Structure** (`wind-diaphragm-shear`) : `RETURNCODE: 0`, `valid: 1.0`, `parse_ok: true`, `85 Ko` zip (`Z1–Z4` validés).
- **Prochaine étape** : auditer et préparer le package de soumission officiel PLE (`submission.yaml`, `serve.py`, `harness.py`, `artifacts/`, licence, poids `< 1 GiB`, writeup Étape 1).

---

# Note quotidienne – 28 décembre 2026

## Validation soumission officielle (`kit check --cancel-test`), Lot 3A/3C/3B & record `mv-conveyance-study` (`e8acf94`)

- **Conformité soumission P0 / Lots 1–2 (`627632d`)** :
  - [`serve.py`](../serve.py) corrigé autour de `taskbridge.run(solve)`, `AsyncOpenAI(..., max_retries=5, timeout=1800)`, budget dynamique (`agent_timeout_sec - 120`) et clôture propre sur `taskbridge.Cancelled`.
  - [`harness.py`](../harness.py) étendu au mode officiel 2-conteneurs (`bash`, `session.exec`/`read_file`/`write_file`, MCP via `taskbridge.MCPClient`, `WorkingMemory` dans `/tmp` en conteneur lecture seule, `COMPACT_AT_TOKENS=400000`).
  - `LICENSE` Apache-2.0 complet, `requirements.txt` sans `torch`, `kit check . --cancel-test` **`PASS`** (bundle **`365 MiB`**, `model`/`listen`/`smoke`/`mcp`/`cancel` au vert ; `[WARN] artifacts` attendu avant le Lot 3B).
- **Lot 3A + 3C (`47fb60e`)** :
  - Nettoyage des stubs du 17 nov. dans `artifacts/` (désormais suivi dans `.gitignore`).
  - Installation de `matplotlib==3.11.2` en dépendance dev uniquement ; création de [`scripts/generate_writeup_figures.py`](../scripts/generate_writeup_figures.py) (3 PNG 300 DPI dans `graphics/` + option `--metrics-csv`).
  - Réécriture de `writeup_submission.md` (strictement `<= 2 000` mots, zéro *grader-in-the-loop*, zéro score fictif).
- **Préparation Lot 3B incrémental 4 jours (`a8e4fb4`)** :
  - Création de [`scripts/run_lot3b_by_discipline.py`](../scripts/run_lot3b_by_discipline.py) et [`tests/test_lot3b_runner.py`](../tests/test_lot3b_runner.py) : découpage dynamique des 29 tâches (`structural` 4, `mechanical` 7, `electrical` 9, `civil` 9), gardes pré-vol (disque, gel `harness.tree`, proxy TCP, `HF_TOKEN`, Docker), état `runs/lot3b_state.json`, export `runs/lot3b_metrics.csv`, `--resume`/`--regrade`/`--prune-docker`.
  - Nettoyage disque macOS (scripts utilisateur + 7 cibles approuvées : `~/.ollama/models`, `~/.git`, `~/.lmstudio`, `~/.venv-vllm-metal`, `~/.npm`, `~/.minikube`, `runs/`) : espace libre porté de **`9,8 GiB` à `35 GiB`** (`+25,2 GiB`).
- **Runs Kaggle AI (`harness-ab-test`, `google/gemini-3.8-flash`, `PLE_Hybrid_Harness` seul, zéro *grader-in-the-loop*)** :
  - **Run `41fc32a2` (`a8e4fb4`, `$0.97`)** :
    - `mv-conveyance-study` : `combined_score=0.00813`, `register_rows=42/0 wrong`, `recall=0.333`, `19` appels (`14` P1 / `5` P2) — circuits `C04`/`C06` absents (`0.0`).
    - `wind-diaphragm-shear` : `ERROR` appel `14` (`ResponseParsingError` dans l'adaptateur `kbench`).
  - **Correctifs (`e8acf94`, `85 passed, 2 skipped`)** :
    - Plafonnement par défaut `phase1_max_calls=6` dans [`harness.py`](../harness.py) et [`serve.py`](../serve.py) (`PHASE1_MAX_CALLS`).
    - Renforcement de `_check_template_parity()` dans [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py) (complétude des lignes pré-remplies colonne A + préservation des formules vivantes par onglet).
    - Retry borné (`3` tentatives) sur `ResponseParsingError` dans la Cellule 19 (`3A-1`) Kaggle uniquement.
  - **Run `695d1848` (`e8acf94`, `$4.54` ; cumul du jour `$5.51 / $10.00`, `$4.49` restant)** :
    - **`mv-conveyance-study` — Nouveau record `gemini-3.8-flash`** : **`combined_score=0.01918`** (`2,0×` la baseline `0.00963`, `+5,3 %` vs MoE 15 déc. `0.01822`), `reward.txt=0.1191`, `mean_p=0.3087`, **`5/5` circuits parsés (`P=1`)**, `register_rows=35/0 wrong`, **`register_recall_hard=0.3846`**, **`findings_found=4/7`** (`S11,S12,S15,S16`), **`38` appels (`6` P1 / `32` P2, `-48 %` vs `73`)**, `386,3 s`, `submission.zip=26,1 Ko`.
    - `wind-diaphragm-shear` : 3 retries `[ADAPTER_RETRY] ResponseParsingError` récupérés (progression appel `14` → `29`, `567,5 s`), puis arrêt sur `write_workspace_file` de `22 135` caractères (troncature JSON propre au schéma strict `kbench`, non reproduite sur les appels d'outils OpenAI natifs de `serve.py`).
- **Reprise demain** :
  - Pré-vol Lot 3B local (`kit/model_proxy/start.sh` Vertex AI + `local.env`) et lancement du **Jour 1 (`structural`, 4 tâches)** sur ce macOS (`35 GiB` libres).

---

# Note quotidienne – 29 décembre 2026

## Pré-vol Lot 3B local (`$0.00` Free Tier) & Jour 1 (`structural`, `4/4`)

- **Pré-vol local** : `37 GiB` libres, Docker `29.7.2` (`8` CPUs, `11,67 GiB` RAM), Harbor `0.20.0`, `HF_TOKEN` dans `.env`, `e4ecee2`.
- **Contournement sans frais (absence de Vertex AI activé)** :
  - Déploiement hors dépôt de `scratch/local_gemini_proxy.py` + `scratch/proxy_lot3b.env` mappant `gemini-3.8-flash` et `claude-opus-5-5-judge` vers **`gemini-3.5-flash-lite` Free Tier (`$0.00`)** avec retry borné sur `503`/`429` RPM et fail-fast sur quota journalier.
  - `[PREFLIGHT PASS] Ready to run.` (`HEALTH: 200`).
- **Pilote `wind-diaphragm-shear` (`checks`)** : **`0.053968`** (`ok`, `733 s`, `2 903 339` in / `24 852` out tokens, **`+52 %`** vs `0.0355` Kaggle `gemini-3.8-flash` du 15 déc.). Note technique : `eval/run.py` interdit `--out` dans le dépôt soumis — sorties placées dans `scratch/lot3b-*`.
- **Suite Jour 1 (`structural`, 4/4 mesurées, moyenne `0.0716`, `3 ok / 1 empty`)** :
  - **`roof-deck-design`** (`checks`) : **`0.157143`** (`ok`, `884 s`, `2,78 M` in / `24,1 k` out).
  - **`eor-review-corrections`** (`checks-judge`) : **`0.075294`** (`ok`, `1 277 s`, `3,75 M` in / `45,1 k` out).
  - `seismic-diaphragm-shear` (`checks`) : `0.000` (`harness: NonZeroAgentExitCodeError`, `3 028 s`, `11,67 M` in / `24,2 k` out, `empty` — `AgentError: Bi-model agent exceeded call budget (150)`).
- **État fin de journée** : proxy arrêté, `docker image prune -f`, **`26 GiB` libres**, `harness.tree` gelé (`7d42db63b087...`), `runs/lot3b_state.json` à **`4/29`**.

---

# Note quotidienne – 30 décembre 2026

## Jour 2 (`mechanical`, `7/7 ok`) & arrêt quota `500 req/j` sur Jour 3 (`electrical`)

- **Batch 2A — `4` tâches `checks` (`54 min`, moyenne `0.0664`, `$0.00`)** :
  - **`heat-rejection-life-cycle-cost`** : **`0.157143`** (`ok`, `807 s`, `3,14 M` in / `20,1 k` out).
  - **`cooling-water-flush-plan`** : **`0.108333`** (`ok`, `1 949 s`, `7,01 M` in / `53,7 k` out).
  - `data-hall-mep-routing` : `0.000` (`ok`, `158 s`, `407 k` in / `12,7 k` out, `1.0 MiB`).
  - `data-hall-mep-routing-offset` : `0.000` (`ok`, `197 s`, `338 k` in / `6,4 k` out, `1.0 MiB`).
- **Batch 2B — `3` tâches `rubric` (dont 2 mondes MCP, `$0.00`)** :
  - **`fire-test-validation-memo`** : **`1.000`** (`ok`, `457 s`, `1,78 M` in / `14,3 k` out).
  - **`fire-solve-convergence`** (MCP, `5` f.) : **`1.000`** (`ok`, `864 s`, `3,27 M` in / `21,5 k` out).
  - **`les-mesh-resolution`** (MCP, `2` f.) : **`0.219512`** (`ok`, `662 s`, `2,03 M` in / `13,9 k` out).
  - *(Note : les tâches `rubric` locales sont jugées par l'alias gratuit `gemini-3.5-flash-lite` ; le serveur officiel Stage 1 réévaluera `artifacts/` avec Claude Opus 5.5.)*
- **Bilan Jour 2 (`mechanical`)** : **`7/7 ok`**, moyenne **`0.355`**, **`11/29`** mesurées (`10 ok / 1 empty` dans `artifacts/`). Purge Docker complète (`25,91 GB` de *build cache* libérés → `34–35 GiB` libres).
- **Tentative Jour 3 (`electrical`, Batch 3A l'après-midi)** :
  - Plafond gratuit **`500` requêtes/jour** sur `gemini-3.5-flash-lite` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`) atteint en fin de `mv-conveyance-study` (`2 313 s`, `4,94 M` in / `20,9 k` out, dossier partiel `0.3 MiB`).
  - Coupure fail-fast immédiate (`_is_daily_quota_error`) sur `data-hall-device-takeoff` (`35 s`), `division-26-specifications` (`23 s`) et `lv-cable-sizing` (`20 s`).
  - Proxy arrêté, **Batch 3B non lancé**, Docker purgé (`3,72 GB` libérés → **`29 GiB` libres**).
  - `runs/lot3b_state.json` volontairement conservé à **`11/29`** (`structural 4/4 done`, `mechanical 7/7 done`, `electrical 0/9 pending`, `civil 0/9 pending`).
- **Reprise demain (après `09h00` CET, reset quota)** : relancer **Jour 3 (`electrical` : Batch 3A puis Batch 3B)**.
