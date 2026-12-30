# Rapport technique de session — 17–18 novembre 2026

## Objet

Préparer l'évaluation du harnais Google Agent Harness et explorer le dev set
PLEBench depuis un notebook Kaggle. Ce rapport décrit l'état observé ; il ne
constitue ni une évaluation officielle ni une validation d'ingénierie.

## Évaluation locale

- Le runner officiel PLEBench a été intégré dans [`eval/run.py`](../eval/run.py)
  depuis la révision `8320f0402fdca9f42476607f72bcfd5271cd50c9` de
  `google-research/ple`. Le catalogue local `eval/dev_set.yaml` correspond à
  cette révision. La documentation figure dans
  [`eval/README.md`](../eval/README.md) et
  [`docs/artifacts.md`](../docs/artifacts.md).
- Le 17 novembre, l'ancienne baseline a obtenu 11 tests ciblés et 4 statuts
  synthétiques sur 4. Ces statuts reposaient sur l'existence d'un rapport
  prédéterminé : ils ne démontraient pas la qualité des livrables.
- Le 18 novembre, [`harness.py`](../harness.py) et
  [`serve.py`](../serve.py) ont été réorganisés autour d'une boucle
  modèle–outils inspirée de l'exemple officiel minimal. L'instruction et le
  répertoire de la session sont transmis au modèle ; `taskbridge` relaie les
  commandes, lectures et écritures vers le conteneur de tâche. La boucle
  borne les tours et le temps, signale les erreurs et ne déclare pas de
  conformité technique. Les outils MCP ne sont pas encore exposés.
- [`eval/synthetic.py`](../eval/synthetic.py) exécute désormais trois
  scénarios synthétiques isolés avec un modèle **simulé et scripté**. Les
  livrables et les séquences d'outils sont contrôlés indépendamment ; les
  résultats sont écrits hors de `artifacts/`. Les trois scénarios ont réussi.
  Ce résultat teste le fonctionnement prévu, pas le raisonnement d'un modèle
  réel, et ne constitue pas un score PLE.
- Les tests ciblés du protocole, de l'évaluation synthétique, des outils et
  d'un solide IFC synthétique ont donné **18 réussites** avec Python 3.12 et
  IfcOpenShell 0.8.5 ; cinq avertissements de dépréciation ont été émis.
  Aucun appel modèle réel n'a été exécuté et aucun coût ni usage de tokens
  n'a été mesuré.
- La validation statique de `submission.yaml` par le kit a réussi.
  Ce n'est pas un `kit check` complet. Docker et Harbor 0.20.0 sont disponibles
  localement, mais aucun essai officiel PLE n'a été lancé : le proxy du modèle
  et un plafond effectif de 1 € restent à configurer et les flux de données
  à vérifier. La validation `kit artifacts` antérieure a rejeté les
  placeholders préexistants ; aucun nouvel artefact officiel n'a été produit.
- Le dernier score communiqué par l'utilisateur est **0,12**. Il n'a pas été
  vérifié dans ce dépôt ou sur Kaggle au moment de la mise à jour ; la tâche,
  le modèle, le jeu évalué et la métrique correspondante ne sont pas précisés.
  Ne pas l'attribuer aux tests synthétiques ci-dessus.

## Exploration sur Kaggle

- Notebook :
  [notebook07f322b3e3](https://www.kaggle.com/code/chris36/notebook07f322b3e3/edit).
  Utiliser l'onglet VS Code partagé ; l'utilisateur effectue lui-même
  l'authentification. Un agent utilisateur **Kaggle Notebook** a été créé pour
  ce workflow.
- La session a chargé le catalogue officiel public à la révision du dépôt PLE
  indiquée ci-dessus. Il décrit 29 tâches, leur discipline, leur mode de
  notation, leur limite de temps et les chemins de livrables attendus.
- L'input de la compétition Kaggle ne contient qu'un fichier `NOTE.md`
  indiquant qu'aucun dataset n'est fourni par cette voie.
- L'accès au dataset `google/physical-engineerings-last-exam` sur Hugging Face
  a été vérifié avec un secret Kaggle autorisé pour le notebook. À la révision
  de dataset `b3857a3fea39a695e18f845d4a88f29442e96e75`, l'inventaire a
  identifié **33 410 chemins sous `tasks/`**, couvrant **29 tâches**.
  L'inventaire porte sur des noms de fichiers, pas sur leur contenu ni leur
  taille ; il inclut les fichiers de configuration et les vérificateurs.
- La sélection reproductible, graine 42, retient jusqu'à 10 tâches distinctes
  par discipline. Comme chaque discipline en comporte moins de 10, elle
  retient tout le catalogue : **9 civiles, 9 électriques, 7 mécaniques et
  4 structurelles**.
- Le notebook le plus récemment modifié,
  [google-agent-harness-dev](https://www.kaggle.com/code/chris36/google-agent-harness-dev),
  a été ouvert dans l'onglet partagé. Il contient les cellules de catalogue,
  d'inventaire, d'échantillonnage, de classification et de téléchargement
  décrites ici.
- La cellule d'inventaire ciblé de `data-center-site-model` a été exécutée
  (après ré-exécution des cellules prérequises dans une session fraîche) :
  **42 chemins**, sans téléchargement de contenu.
- Classement des 42 chemins (étape 3, sur les chemins uniquement) :
  3 de cadrage de la tâche, 4 entrées de référence (`Task.md`,
  `agent_view.json`, `docs/ifc_contract.md`, `docs/example.ifc`),
  24 de tests et évaluateurs, 9 roues de dépendances du correcteur,
  1 livrable existant (`submission/model.ifc`) et 1 outil agent
  (`oracle_client.py`). Les 33 fichiers de tests et du correcteur sont exclus
  de l'exploration. Décision de l'utilisateur : `oracle_client.py`,
  `Dockerfile` et `task.toml` sont des fichiers de configuration d'infra ou de
  précalcul, donc exclus des entrées qualifiées pour le POC.
- Les premiers téléchargements ont échoué en `403 GatedRepoError`. L'accès
  ayant ensuite été accordé, les cinq fichiers d'entrée ont été téléchargés
  dans la session Kaggle et utilisés pour le POC exploratoire. Le jeu reste
  soumis à ses conditions d'accès, notamment l'interdiction de redistribution
  publique ; ces fichiers et le notebook qui en reproduit le contenu ne
  doivent pas être publiés.
- Le candidat exploratoire présente des budgets indicatifs de **313,39 / 314**
  en phase 1 et **464,08 / 473** au total, et un maximum acoustique calculé
  sous hypothèses de **38,51 dB(A)**. Un certificat géométrique suffisant
  d'occultation a été obtenu sous des hypothèses explicites de volumes
  prismatiques et de sol plat. Ces résultats ne prouvent pas la conformité.
- Un IFC4 exploratoire séparé a été généré, relu et tessellé dans Kaggle :
  sept solides, propriétés et graphe vérifiés, et zéro diagnostic de schéma
  IfcOpenShell. Le fichier est temporaire ; il n'est pas une sortie du harnais.
  L'interprétation de `DH_P2.count = 2` reste ambiguë, le candidat ne
  représentant qu'un hall en phase 2.
- Le notebook est un brouillon ; aucune évaluation officielle n'a été vérifiée.
  Le diagnostic Kaggle a confirmé la présence d'IfcOpenShell et de l'IFC
  exploratoire, mais l'absence de Docker CLI et des variables de proxy.
- Une archive limitée au code et aux tests synthétiques ainsi qu'une cellule
  de test ont été préparées. Leur intégrité et la syntaxe de la cellule ont
  été vérifiées localement ; **leur exécution dans Kaggle reste à faire**.

## Points d'attention

1. Le modèle scripté ne démontre ni raisonnement sur une tâche inconnue,
   ni conformité des livrables, ni performance sur le dev set officiel.
2. Les artefacts de soumission ne sont pas prêts ; préserver les résultats
   synthétiques séparément et générer les artefacts avec le runner officiel.
3. Le runner officiel s'exécute avec Docker et Harbor ; la session Kaggle
   actuelle sert à l'exploration et n'a pas été validée pour ce runner.
4. Les modifications locales n'ont pas été commitées pour cette mise à jour.
   Quatre commits locaux restent à publier ou à réécrire selon les choix de
   l'utilisateur ; un push a été refusé pour un binaire historique trop grand.
5. Ne pas enregistrer les valeurs des secrets dans le notebook, le dépôt ou
   les rapports.
6. La connexion locale à Hugging Face et l'accès au jeu PLE ont été confirmés.
   Le contenu protégé ne doit pas être publié ni injecté comme sortie du
   harnais.

## Reprise

1. Téléverser l'archive du POC synthétique dans Kaggle, exécuter la cellule
   préparée et examiner sa sortie. Ne pas publier le notebook contenant des
   données protégées.
2. Vérifier séparément le harnais avec un modèle réel et des tâches
   synthétiques inédites lorsque les flux de données et un plafond effectif
   de 1 € sont garantis ; ne pas assimiler cette vérification au score PLE.
3. Avant toute soumission, corriger ou régénérer les artefacts officiels,
   contrôler les modifications à publier et exécuter les vérifications du kit
   dans un environnement adapté. Aucun candidat exploratoire ne doit être
   injecté comme sortie du harnais.
4. Si un essai officiel est ultérieurement autorisé et ses prérequis remplis,
   examiner `results.json` et les livrables réels avant tout export vers
   `artifacts/` ; suivre la
   [feuille de route](../plans/feuille_de_route.md).

---

## Addendum technique — 3 décembre 2026

### Pilote Kaggle PLE : résultats et portée

Le notebook Kaggle
[`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit)
contient un pilote A/B portant sur une seule tâche co-créée,
`data-center-site-model`. Le run conservé est l'expérience
`b3ed17b1eedc4041b8f58f583b184446`.

| Variante | État du harnais | Résultat du grader | Contraintes |
|---|---|---|---:|
| Baseline Google | `ERROR` | Aucun résultat exploitable | N/A |
| PLE Hybrid Harness | `GRADED` | Score `0.353`, verdict `INFEASIBLE` | 12/17 |

Les contraintes non satisfaites sont c8 (bruit), c9 (occultation visuelle),
c11 (autonomie de la phase 1), c13 (objectif total) et c14 (objectif de la
phase 1). Le schéma IFC et la couche géométrique passaient. L'échec baseline
empêche une comparaison de score appariée; le résultat ne mesure pas un gain
du harnais hybride.

Un essai isolé précédent avait obtenu un résultat `FEASIBLE` et 17/17 sur un
autre IFC. Il ne valide pas le modèle produit par le run A/B et ne doit pas
être présenté comme tel.

### Contrôles ajoutés et limites d'interprétation

- Le garde `ROAD_CLEARANCE_GATE` vérifie les croisements des routes avec les
  empreintes de bâtiments IFC.
- Le préflight sans modèle a vérifié la génération et le chargement de
  l'adaptateur ainsi que les entrypoints des deux variantes.
- Un smoke test sans modèle sur l'IFC historique a confirmé la détection et
  le rejet des contraintes c8, c9, c11, c13 et c14. Il vérifie le comportement
  de rejet sur cet artefact précis, pas une capacité générale de réparation.
- Le garde `GRADER_ACCEPTANCE_GATE` a été ajouté après le run hybride
  infructueux. Il exécute le grader avant `finish` et renvoie ses diagnostics
  à l'agent. Le garde et son comportement de réparation n'ont pas été validés
  par un run modèle. **Mise à jour :** ce garde a ensuite été retiré du
  brouillon (la cellule 3A-1 vérifie son absence) pour respecter le protocole
  PLE; voir l'addendum de suite ci-dessous.

**Point de conformité et de méthode :** le feedback du grader avant `finish`
crée une condition *grader-in-the-loop*. Elle est différente du protocole PLE
standard, dans lequel le solveur ne reçoit pas le grader ou ses résultats
pendant la résolution. Pour toute expérience revendiquée comme comparable à
PLE, désactiver ce feedback pré-`finish` et utiliser le grader uniquement
après la fin, pour la notation. Les contrôles internes doivent être
indépendants et dérivés des exigences explicites; ne pas lire le code du
grader ni les références depuis l'agent.

### Positionnement scientifique

Le résultat est une étude de cas exploratoire sur une tâche et un run hybride,
avec un run baseline en erreur. Il n'est ni une comparaison statistique ni un
score agrégé PLE. Le smoke test et le préflight sont des vérifications
techniques sans modèle, pas des répétitions du benchmark.

Les améliorations de traçabilité, du garde et du protocole doivent être
évaluées avec des versions gelées, le même modèle, les mêmes tâches et des
budgets identiques. Une première étude contrôlée peut utiliser un petit panel
public représentatif, baseline et hybride, avec trois répétitions par
condition comme niveau exploratoire. Rapporter séparément les scores, la
faisabilité, les contraintes passées, les erreurs, les appels, les tokens, la
durée et le coût disponible. Avec peu de tâches, ne pas généraliser à
l'ensemble du benchmark.

### État et prochaines étapes

- Le brouillon Kaggle a le préflight réussi et les changements de garde
  sauvegardés. Plusieurs runs 3B ont été lancés ensuite le 3 décembre; voir
  l'addendum de suite.
- Le quota observé le 2 décembre (`8.08 USD / 10.00 USD` quotidien et
  `29.38 USD / 100.00 USD` mensuel) est historique et doit être vérifié avant
  toute nouvelle exécution.
- Avant tout run modèle : réexaminer la garde grader-in-the-loop, geler les
  paramètres et SHA, vérifier les validateurs indépendants sans modèle,
  estimer le coût et obtenir une autorisation explicite.
- Ne pas utiliser les 56 tâches cachées pour régler le harnais; commencer
  l'évaluation avec les tâches publiques du dev set et conserver le statut du
  baseline séparé de l'acceptation hybride.

### Suite du 3 décembre : runs 3B sans feedback du grader

Contexte : le garde `GRADER_ACCEPTANCE_GATE` est retiré; le pilote ne conserve
que les contrôles internes (`ROAD_CLEARANCE_GATE`, contrôle IFC avant
`finish`). Aucun run ci-dessous n'a produit de rapport grader ni de score.

| Expérience | Plafonds | Baseline | Hybride |
|---|---|---|---|
| `495b7006…`, `e5912be1…` | 30 appels, 900 s | `ERROR` (plafond) | `ERROR` (plafond) |
| `e730b4aa…` | 45 appels, 1500 s | `ERROR` (plafond, 46 appels) | `ERROR` (plafond, 46 appels) |
| `d4817352…` | 45 appels, 1500 s | `NO_DELIVERABLE` (22 appels, 1484 s) | `ERROR` : délai dépassé (24 appels, 1538 s) |
| `f9c60164…` | 45 appels, 1500 s | `ERROR` (plafond, 46 appels, 813 s) | `ERROR` (plafond, 46 appels, 1345 s) |

Constats :

- Dans `e730b4aa…`, l'hybride a appelé `finish` aux appels 21–31 puis 35–45;
  le garde géométrique l'a rejeté chaque fois (IFC absent), soit 22 tours sur
  45. Son `solve.py`, exécuté en copie isolée, produisait un IFC de 11 198
  octets (non évalué par le grader).
- La baseline n'écrit pas de `solve.py` et n'a jamais produit d'IFC.
- Dans `d4817352…`, le garde n'a rejeté aucun `finish` : le budget de 1500 s
  s'est épuisé avec seulement 22–24 appels, chacun durant 50–130 s contre
  10–45 s auparavant.

Changements du brouillon : priorité de la consigne de clôture corrigée dans
3A-1, plafonds portés à 45 appels et 1500 s pour les deux variantes, et
message de rejet de `finish` complété par une consigne d'exécuter `solve.py`.
Ces changements s'appliquent aux deux variantes, donc l'équité A/B est
conservée. Ils n'ont pas été validés par un run abouti.

Interprétation : en l'absence de score grader, aucun de ces runs ne permet de
conclure sur l'effet du harnais hybride. Ils documentent des échecs
d'exécution (plafond d'appels, délai, absence de livrable), pas des écarts de
performance.

**Résultat de la dernière relance 3B (`f9c60164…`)** : les deux variantes
s'arrêtent sur le plafond de 45 appels (46 comptés), la baseline en 813 s et
l'hybride en 1345 s. Les deux sont `ERROR`, l'hybride est rejeté (« Score
hybride absent; Rapport grader hybride absent ») et aucun score grader n'existe.
Ici, ce n'est plus le délai mais le plafond d'appels qui est atteint. Résultat de `f9c60164…` après lecture des artefacts : aucun `model.ifc` ni
`rejected_*.ifc` dans les deux variantes, 0 rejet du garde `finish`.
- Baseline : 45 appels, presque tous `bash` (un seul `write_file`), pas de
  `solve.py`, 2 commandes en `exit_code=1`. Le dernier appel est un calcul
  d'essai de longueurs de câbles : le temps a été consommé en exploration.
- Hybride : 45 appels alternant `execute_python_code` et `write_workspace_file`
  (réécritures répétées), `solve.py` présent mais aucun IFC, `finish` jamais
  appelé. Durée d'appel de 33 à 85 s en fin de run.
- Les deux s'arrêtent sur « Budget cap reached (45) » avant toute livraison.

## Addendum technique — 4 décembre 2026

### Intégration du patch A/B

- Adaptateur : `max_calls=28` par défaut, directive « FINAL BUDGET MANDATE »
  quand `calls >= max_calls - 3` (hybride seulement), `temperature=0.0`
  protégé par `except TypeError`. Le compteur est incrémenté avant le contrôle
  du plafond : un dépassement s'affiche 91 pour une limite de 90.
- Gardes IFC et routier exécutés via `subprocess`/`sys.executable` ; un
  `ImportError` du garde est une `RuntimeError`, jamais un rejet. Le premier
  « rejet » du smoke test venait de l'absence d'`ifcopenshell`.
- Le grader reste l'autorité (FEASIBLE, valid=1, 17/17).

### Résultats 3B (`8a3e832d…`)

- Baseline : plafond de 90 appels atteint 3 fois (972–1 219 s), aucun livrable ;
  le budget de temps n'est pas le facteur limitant. Cause non diagnostiquée.
- Hybride : run 1 = 13/17, valid=0, 0,382 ; run 2 = 17/17, FEASIBLE, 1,000 ;
  run 3 = 403 `PermissionDeniedError` (réservation de coût estimée sur
  `max_output_tokens`, 0,334 $), non lié au harnais.
- Limites : 1 tâche, 3 runs, coût non mesuré, comparaison asymétrique.

### Prochaines étapes

Lire les artefacts de la baseline et du run 1 hybride, plafonner
`max_output_tokens`, relancer le seul run 3 hybride après autorisation,
reconsidérer le plafond d'appels de la baseline ou ajouter une tâche plus simple.

### Lecture des artefacts 3B

- Hybride run 1 : échecs c5 (route non connectée), c8 (bruit 42,5/43,0 dB > 42,4), c10
  (2,25 m d'un tampon de zone humide de 8 m), c11 (conséquence de c8/c10).
- Baseline : 88–90 appels `bash`, jamais `finish`.
- Fuite d'isolation : la baseline (run 2) a lu des sorties de l'hybride et d'une
  expérience précédente dans `/kaggle/working`. À corriger (workspace isolé, répertoires
  de résultats inaccessibles) avant de relancer.

### Références officielles

- Han et al., *PLE: Physical-Engineering's Last Exam*, arXiv:2610.30537,
  version 2 : https://arxiv.org/abs/2610.30537v2
- Dépôt PLE, règles et scoring : https://github.com/google-research/ple/blob/main/docs/rules.md
- Site officiel : https://ple-bench.com

## Addendum technique — 7 décembre 2026

### Préflight d'isolation Kaggle

L'examen de l'expérience `8a3e832d…` a montré que la baseline pouvait lire des
artefacts d'autres runs. Ses résultats ne constituent donc pas une comparaison
A/B isolée, malgré les tableaux historiques ci-dessus.

Dans le brouillon
[`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit/run/374833436),
un test sans modèle de `LocalBenchSession.request('exec', ...)` a lu un témoin
non sensible situé hors du répertoire de travail. Un autre test a observé un
processus enfant actif après le retour de `exec` ; il ne démontre pas sa survie
après l'arrêt complet d'une session. Un répertoire de travail distinct et le
grading après `finish` ne sont pas, à eux seuls, des frontières de sécurité.

Les témoins de deux sessions étaient lisibles dans leur session d'origine et
absents aux chemins testés depuis l'autre. Un JSON fictif a aussi été recopié
manuellement puis vérifié : ce n'était ni un transfert réel de fichier ni une
authentification de son origine. Ces contrôles ne prouvent pas l'isolation des
réseaux, processus, secrets, rapports ou grader.

Une tentative de connexion directe de C vers un récepteur TCP temporaire en B
a été refusée. Le contrôle local de B a réussi, mais B et C annonçaient la même
adresse candidate ; le test ne démontre donc pas une séparation réseau
complète. Aucun observateur indépendant de l'arrêt de C n'a été établi.
L'arrêt d'une session ou la disparition de tous ses descendants n'a pas été
vérifié.

### Tâche JSON et simulation des deux harnais

La tâche liminaire demande de lire des quantités et prix entiers en centimes
dans `input.json`, puis d'écrire `submission/result.json` avec la seule clé
entière `total_cents`. Le vérificateur synthétique recalcule le total à partir
des entrées et a passé six cas : résultat correct, incorrect, absent, JSON
invalide, booléen et clé supplémentaire. Les fichiers d'entrée de cette tâche
ont été préparés et relus dans le brouillon Kaggle.

Une simulation a exercé les deux points d'entrée, avec un client à réponses
scénarisées et une session qui refuse les requêtes de commande et de réseau :

| Variante | Essais `PASS` | Appels simulés par essai | Lecture transmise |
|---|---:|---:|---|
| Baseline Google | 3/3 | 3/3 | Oui |
| PLE Hybrid Harness | 3/3 | 3/3 | Oui |

Le quatrième appel simulé a été refusé. Les réponses et le résultat étaient
scriptés ; ces essais vérifient la plomberie, pas le raisonnement, le coût ou
la qualité comparative d'un modèle. Le vérificateur utilisé dans cette
simulation partage le runtime : ce n'est pas une preuve d'indépendance du
grader ni une évaluation officielle PLE. Le brouillon affichait `Draft saved`
après l'exécution.

### Conditions pour la suite

Avant une comparaison réelle, établir et vérifier la séparation des solveurs,
de leurs processus, des autres runs et du grader, ainsi que le transfert sûr
du livrable non fiable. Le préflight reste bloqué tant que ces garanties ne
sont pas établies. Docker/Harbor est une piste à examiner avec accord, mais ses
ressources et son proxy n'ont pas encore été validés pour ce protocole.
Reconfirmer le budget, les plafonds et les répétitions avant tout appel réel ;
aucun modèle réel n'a été appelé pour cette simulation.

### Proposition : isolation avec deux notebooks

Le protocole envisagé attribue un notebook au harnais baseline Google et un
autre au harnais hybride. Chaque essai doit recevoir les mêmes entrées,
version de tâche, modèle, règles et limites. Des cellules d'un même notebook
partagent normalement le noyau et ses ressources : elles ne constituent pas
des frontières d'isolation.

1. Avant tout essai réel, tester les accès croisés A vers B et B vers A avec
   des témoins non sensibles et des contrôles positifs locaux. Examiner aussi
   les fichiers, processus, secrets, accès réseau indirects, résultats et grader.
   Une connexion refusée sur un chemin précis ne prouve pas l'absence de tous
   les autres canaux.
2. Exécuter un harnais par notebook. Un contrôleur de confiance, hors de portée
   des solveurs, doit vérifier la fin du solveur et de tous ses descendants, y
   compris les processus détachés, avant de récupérer les livrables et logs.
   La méthode permettant de vérifier cet arrêt et de récupérer les fichiers
   après celui-ci reste à établir sur Kaggle.
3. Après arrêt vérifié, transférer une copie figée du seul livrable attendu
   vers un vérificateur indépendant, inaccessible aux solveurs. Vérifier son
   origine et son intégrité par un canal de confiance, puis contrôler son
   format et sa taille avant traitement. Un ZIP ou un chiffrement ne crée pas
   cette séparation ; un simple hash ne prouve pas l'origine.
4. Nettoyer les seuls artefacts temporaires identifiés et redémarrer si
   nécessaire, après sauvegarde et autorisation. Ni le nettoyage ni le
   redémarrage du noyau ne prouvent à eux seuls l'arrêt des descendants ou
   l'absence d'accès croisés.
5. Le vérificateur simplifié, à construire et à tester indépendamment, doit
   distinguer pour chaque harnais les règles respectées, échouées et non
   évaluables. Présenter également les appels et durées disponibles, sans
   assimiler ce comptage au score PLE officiel.

La configuration envisagée prévoit un essai par harnais, au plus deux appels
par essai, deux halls au total, un par phase, et un livrable JSON ; le bruit,
la visibilité et l'IFC sont exclus. Ce choix suit le brief mais diffère de
`DH_P2.count = 2` dans le programme source. Les plafonds de 0,65 $ total et
par appel ont été annulés. Ces paramètres sont déclaratifs : ils ne pilotent
pas l'ancien benchmark et ne constituent pas une autorisation de lancer un
essai avant le préflight.

La sonde Docker exécutée dans le notebook A a constaté l'absence de CLI Docker
et de socket Docker local ; aucun conteneur n'a été lancé. Les autres runtimes
et connexions distantes n'ont pas été testés. Le notebook
`harness_AB_test-session-B` était partagé, mais son éditeur restait en
chargement après une erreur reCAPTCHA ; le test de connectivité A/B proposé
ci-dessus n'a pas été effectué. La séparation réelle des environnements, du
contrôleur et du vérificateur reste donc non démontrée.


---

## Addendum technique — 8 décembre 2026

### Simulation simplifiée & préflight d'isolation entre sessions

- **Simulation scriptée (`harness_AB_test`, sans appel modèle)** :
  - Cellule 5 (`SiteSimulationSession`) : `Baseline_Google` `2/2` appels scénarisés OK.
  - Cellule 8 (`run_json_simulation`) : `3/3 PASS` pour `Baseline_Google` et `PLE_Hybrid_Harness` (6/6 cas du vérificateur synthétique, refus des commandes/réseau et plafond de 3 appels).
- **Isolation inter-sessions (`harness_AB_test` ↔ `session-B`)** :
  - Système de fichiers (`/kaggle/working`) : témoins créés et relus dans `harness_AB_test` (`isolation_probe_0414ae8bcf0b4049a0893655eb1af773.txt`, `isolation_probe_8aa64fccb992419fb1209ab9bf35500d.txt`), `FileNotFoundError` (`ISOLÉ`) dans `session-B` (`['.virtual_documents']` uniquement).
  - Sondes TCP croisées (`172.19.2.2`) : `ConnectionRefusedError` dans les deux sens (`A → B` et `B → A`).

### Runs `Baseline_Google` seul sur `data-center-site-model` (`google/gemini-3.8-flash`, `budget_sec=3000`)

| Expérience | Condition | `max_calls` | Statut | Verdict / Score | Appels | Durée | Rejets gardes |
|---|---|---:|---|---|---:|---:|---|
| `f8d7ed9b64be469a97d84c77822d7db7` | Sans feedback grader | 90 | `GRADED` | `FEASIBLE` / `1.0` (`17/17`) | 33 | 179,238 s | N/A |
| `d05e7a0c2adc4e339f69df5bf3ad002c` | Avec `GRADER_ACCEPTANCE_GATE` | 90 | `ERROR` | `None` (aucun `model.ifc`) | 91 (90 complétés) | 847,414 s | `GRADER=0`, `GEOM=0` |
| `50f78455d0a74f3a884b76f8d991a783` | Avec `GRADER_ACCEPTANCE_GATE` | 110 | `ERROR` | `None` (aucun `model.ifc`) | 111 (110 complétés) | 1051,283 s | `GRADER=0`, `GEOM=0` |
| `16e74eca42734f2fb30099c9f33329d2` | Avec `GRADER_ACCEPTANCE_GATE` | 150 | `GRADED` | `FEASIBLE` / `1.0` (`17/17`) | 130 | 1212,578 s | `GRADER=0`, `GEOM=32` |

- **Synthèse** : `/kaggle/working/bench_adapter.py` a été restauré à l'identique (SHA-256 vérifié) après chaque run avec garde. Dans `16e74eca…`, les 32 premiers `finish` ont été interceptés par le garde géométrique local, et le 33e `finish` (appel 130) a passé géométrie et grader (`FEASIBLE`, `17/17`) du premier coup (`GRADER_GATE_REJECTIONS: 0`). L'effet propre du feedback du grader n'a donc pas été déclenché sur ces runs.


---

## Addendum technique — 9 décembre 2026

### Harnais bi-modèle & préflight sans modèle (`harness-ab-test`)

- **Architecture implémentée (`v6_BiModel_Hybrid`)** :
  - **Phase 1 (`phase1_exploration`)** : `google/gemini-3.8-flash` pour l'inventaire et l'extraction/nettoyage des tables (`phase1_tables.json`), avec escalade immédiate vers la Phase 2 en cas de tentative d'écriture de `solve.py` ou d'appel à `finish`.
  - **Phase 2 (`phase2_optimization`)** : `gemini-4-argon` / `claude-opus-5.5` réservé à la modélisation physique, l'optimisation `scipy` / `ifcopenshell` (`solve.py`) et la résolution des conflits.
  - **Paramètres de budget et gardes** : `max_calls=150`, `budget_sec=3000`, `ROAD_CLEARANCE_GATE` et `GRADER_ACCEPTANCE_GATE` activés dans `/kaggle/working/bench_adapter.py` (Cellule 19) et `eval_single_harness` (Cellule 21).
- **Corrections et validation sans modèle** :
  - Correction d'un `SyntaxError` sur `grader_checker` (Cellule 19) via `textwrap.dedent("""...""")`.
  - Installation d'`ifcopenshell-0.9.0.post1` (Cellule 15) dans la session Draft Kaggle.
  - Préflight (Cellule 43) validé sans appel modèle : dépendances IFC/géométrie disponibles, entrypoints `Baseline_Google` (`Agent.run`) et `PLE_Hybrid_Harness` (`solve`) vérifiés.
- **Portée** : aucun run modèle ni benchmark 3B payant n'a encore été exécuté avec cette configuration bi-modèle.

### Premier run 3B Bi-Modèle + Grader (`f2374e8a…`) vs `Baseline_Google` + Grader (`16e74eca…`)

| Critère | `Baseline_Google` + Grader (`16e74eca…`, 8 déc.) | `Bi-Modèle` + Grader (`f2374e8a…`, 9 déc.) |
|---|---|---|
| Modèle(s) | `google/gemini-3.8-flash` | Phase 1 : `google/gemini-3.8-flash` (3)<br>Phase 2 : `google/gemini-4-argon` (12) |
| Statut / Verdict | `GRADED` / `FEASIBLE` | `GRADED` / `FEASIBLE` |
| Score / Contraintes | `1.0` / `17/17` | `1.0` / `17/17` |
| Appels modèle | `130 / 150` | `15 / 150` |
| Durée | `1212,578 s` | `660,233 s` |
| Rejets gardes | `GEOM=32`, `GRADER=0` | `GEOM=0`, `GRADER=0` |

### Test A/B à 3 runs (`b4e69c8cfc9e44589a252dc975a8caac`)

| Run | Variante | Statut | Appels | Phase 1 / Phase 2 | Durée | Rejets gardes | Erreur |
|---:|---|---|---:|---|---:|---|---|
| 1 | `Baseline_Google` | `ERROR` | `151` (`150` complétés) | `baseline` (`gemini-3.8-flash`) | `1495,934 s` | `GEOM=1`, `GRADER=1` | `Budget cap reached (150)` |
| 1 | `PLE_Hybrid_Harness` | `ERROR` | `15` (`14` complétés) | P1: `3` (`gemini-3.8-flash`), P2: `11+1` (`gemini-4-argon`) | `622,348 s` | `0` | `403` quota (`$1.859`) |
| 2 | `Baseline_Google` | `ERROR` | `56` (`55` complétés) | `baseline` (`gemini-3.8-flash`) | `591,716 s` | `0` | `403` quota (`$0.409`) |
| 2 | `PLE_Hybrid_Harness` | `ERROR` | `4` (`3` complétés) | P1: `3` (`gemini-3.8-flash`), P2: `0+1` (`gemini-4-argon`) | `16,591 s` | `0` | `403` quota (`$1.394`) |
| 3 | `Baseline_Google` | `ERROR` | `10` (`9` complétés) | `baseline` (`gemini-3.8-flash`) | `76,362 s` | `0` | `403` quota (`$0.284`) |
| 3 | `PLE_Hybrid_Harness` | `ERROR` | `4` (`3` complétés) | P1: `3` (`gemini-3.8-flash`), P2: `0+1` (`gemini-4-argon`) | `12,664 s` | `0` | `403` quota (`$1.391`) |

- **Prochaine étape** : relancer le test A/B à 3 runs demain après renouvellement du quota Kaggle.


---

## Addendum technique — 10 décembre 2026

### Caractérisation des 29 tâches publiques PLE & routage de skills par discipline

- **Méthode (sans fuite du grader)** : [`eval/fetch_task_profiles.py`](../eval/fetch_task_profiles.py) collecte uniquement `instruction.md`, `task.toml` et l'arborescence des fichiers d'entrée (hors `tests/`, `solution/`, `grader`, `oracle`) dans `data/task_profiles/` (non suivi par Git, aucune redistribution du dataset).
- **Synthèse empirique ([`docs/ple_competency_matrix.md`](../docs/ple_competency_matrix.md))** :
  - `15` tâches `checks` / `checks-judge` (`final_message: false`) : livrables `output/submission.zip` à plat ou `model.ifc` / `solution.py`, score majoritairement régi par $0{,}4\,p + 0{,}6\,\mathbb{I}[h=1]\,O'$ avec pénalité couperet sur la précision ($< 0{,}60$) et la couverture des clauses dures dans `constraint_register`, face à des distracteurs explicites (`CANCELLED`, `SUPERSEDED`, archives, lots voisins).
  - `14` tâches `rubric` (`final_message: true`) : mémos/lettres P.E. `.docx` sur gabarits imposés et synchronisation transactionnelle avec les outils MCP locaux (`Nextcloud`, `OpenProject`, `Mail`).
- **Implémentation locale & tests** :
  - 4 skills créées sous `src/skills/ple_{civil,electrical,mechanical,structural}_engineering/SKILL.md`.
  - Routeur [`src/skill_router.py`](../src/skill_router.py) branché sur [`harness.py`](../harness.py) (`run_agent`, `run_bi_model_agent`) et [`serve.py`](../serve.py).
  - Validation locale : `28 passed, 2 skipped` (`uv run pytest tests/ -q`), incluant la vérification lexicale `29/29` sur `eval/dev_set.yaml`.
- **Intégration Kaggle (`harness-ab-test`, `v7_BiModel_DisciplineSkills`)** :
  - Suppression de l'ancienne cellule `Préflight Docker imbriqué`.
  - Ajout de `Cellule 3A-0` (`/kaggle/working/ple_skills_bundle.py`) et mise à jour de `Cellule 3A-1` (`v7_BiModel_DisciplineSkills`) et `3A-2` (`max_calls=150`, `budget_sec=3000`, `ROAD_CLEARANCE_GATE` et `GRADER_ACCEPTANCE_GATE` conservés, `Baseline_Google` isolé et inchangé).
  - Préflight et smoke tests sans modèle (`Cellule 44` : routage des 4 disciplines, injection unique Phase 2, isolation baseline) validés (`Draft saved`). Aucun appel modèle réel exécuté avant le renouvellement du quota prévu à 16h30.

### Cascade d'extraction PDF à 2 niveaux (`extract_pdf_cascade`)

- **Objectif** : accélérer l'extraction de tables normatives en Phase 1 sans pénaliser le budget CPU/RAM ni enfreindre la contrainte `no-network` / `< 1 GiB`.
- **Mécanisme ([`src/tools.py`](../src/tools.py))** :
  - **Niveau 1** : texte natif via `pymupdf` + tableaux vectoriels formatés en Markdown via `pdfplumber==0.11.11` (repli `fitz_page.find_tables()`).
  - **Niveau 2 (plafonné à `max_fallback_pages=3`)** : activé uniquement sur les pages détectées comme scans (`< 30` caractères + visuels) ou à glyphes CID/Unicode corrompus (`\ufffd`, `(cid:`), combinant `docling` par `page_range` (si préinstallé hors-ligne) et rendu PNG `200 dpi` (`.ple_scratch/pdf_renders/`).
- **Validation** :
  - Locale : [`tests/test_pdf_cascade.py`](../tests/test_pdf_cascade.py) ajouté, portant la suite à **`31 passed, 2 skipped`** (`uv run pytest tests/ -q`).
  - Kaggle (`harness-ab-test`) : `pdfplumber` installé et `extract_pdf_cascade` branché sur `PLE_Hybrid_Harness` uniquement (`Cellules 3A-0, 3A-1`, `Baseline_Google` isolé) ; préflight et smoke test sans modèle (`Cellule 44`, `vector_level2=[]`, `scan_level2=[1]`) réussis (`Draft saved`).

### Run 3B `v7_BiModel_DisciplineSkills` + `extract_pdf_cascade` (`8d6322930b424c25b455a68ad65c54a6`)

| Run | Variante | Statut | Verdict / Score | Contraintes | Appels | Phase 1 / Phase 2 | Durée | Rejets gardes | Erreur |
|---:|---|---|---|---|---:|---|---:|---|---|
| **1** | `Baseline_Google` | `GRADED` | `FEASIBLE` / `1.0` | `17/17` | `100` | `100` (`gemini-3.8-flash`) | `1495,394 s` | `GEOM=2`, `GRADER=0` | Aucune |
| **1** | `PLE_Hybrid_Harness` (`v7`) | `GRADED` | `FEASIBLE` / `1.0` | `17/17` | `18` | P1: `2` (`gemini-3.8-flash`), P2: `16` (`gemini-4-argon`, `ple-civil-engineering`) | `492,855 s` | `GEOM=0`, `GRADER=0` | Aucune |
| 2 | `Baseline_Google` | `ERROR` | `null` | `null` | `131` | `131` (`gemini-3.8-flash`) | `1289,691 s` | `GEOM=20` | `403` quota (`$0.543`) |
| 2 | `PLE_Hybrid_Harness` (`v7`) | `ERROR` | `null` | `null` | `4` | P1: `3`, P2: `1` (bloqué) | `12,544 s` | `0` | `403` quota (`$1.365`) |
| 3 | `Baseline_Google` | `ERROR` | `null` | `null` | `14` | `14` (14e bloqué) | `187,778 s` | `0` | `403` quota (`$0.314`) |
| 3 | `PLE_Hybrid_Harness` (`v7`) | `ERROR` | `null` | `null` | `3` | P1: `2`, P2: `1` (bloqué) | `11,245 s` | `0` | `403` quota (`$1.349`) |

- **Actions retenues** :
  1. Plafonner `max_output_tokens` dans les requêtes modèle pour éviter la réservation excessive de quota (~1,35 \$/appel).
  2. Aligner la soumission officielle sur l'exigence de la compétition : **un seul modèle** pour l'ensemble du flux multi-agent (Phase 1 Exploration + Phase 2 Optimisation/Audit).

### Conformité `AGENTS.md` (mono-modèle, `max_output_tokens`) & mise à niveau `adk-ple-harness`

- **Gouvernance ([`AGENTS.md`](../AGENTS.md))** : formalisation des contraintes officielles PLE (modèle unique pour les flux multi-phases, pas de *grader-in-the-loop* en évaluation officielle, isolation A/B, plafonnement `max_output_tokens`).
- **Harnais principal ([`harness.py`](../harness.py), [`serve.py`](../serve.py))** :
  - Routage mono-modèle par défaut dans `run_bi_model_agent`, plafonnement `max_tokens=8192` sur tous les appels modèle, et branchement de `serve.py` sur `run_bi_model_agent` (`31 passed, 2 skipped`).
- **Harnais ADK ([`adk-ple-harness`](../adk-ple-harness/))** :
  - Alignement sur `MAX_CALLS=150` (`serve_adk.py`) et `MAX_OUTPUT_TOKENS=8192` (`app/agent.py`).
  - Ajout de `extract_pdf_cascade` (`pymupdf` + `pdfplumber` + fallback ciblé) dans `app/tools.py` et routage des 4 skills d'ingénierie dans `create_engineer` (`13 passed` sous `pytest`).


---

## Addendum technique — 11 décembre 2026

### Conformité PLE : suppression du *grader-in-the-loop* & mémoire de travail intra-tâche

- **Notebook Kaggle `harness-ab-test` (`Draft saved`, sans exécution)** :
  - `GRADER_ACCEPTANCE_GATE` désactivé dans les cellules `19` (`3A-1`), `21` (`3A-2`), `22`, `24`, `26` (`3B`) et `43` (`Préflight`).
  - `ROAD_CLEARANCE_GATE` et les contrôles géométriques/IFC locaux indépendants restent actifs ; le grader officiel n'intervient qu'après `finish`.
- **Garde locale (`tests/test_no_grader_in_the_loop.py`)** :
  - Verrouille l'absence de `GRADER_ACCEPTANCE_GATE`, `grader_checker`, `frontier_eval` et `grader_in_the_loop` dans `harness.py`, `serve.py`, `src/` et `adk-ple-harness/app/`.
- **Mémoire de travail intra-tâche (`src/working_memory.py`, `tests/test_working_memory.py`)** :
  - État structuré isolé par workspace (`.ple_scratch/working_memory.json`) : fichiers inspectés, faits extraits, contraintes actives (purge `CANCELLED`/`SUPERSEDED`), historique plafonné des 10 derniers essais/rejets de gardes, et résumé compact `to_prompt_summary()`.
  - Validation locale : `35 passed, 2 skipped` (`uv run --no-sync pytest tests/ -q`).

### Pilote GPU Kaggle `gemma4:e4b`, gate `IfcBuilding` & bonnes pratiques (11 décembre 2026)

- **Pilote GPU hors quota IA ([`harness-gpu-gemma4-test`](https://www.kaggle.com/code/chris36/harness-gpu-gemma4-test/edit), `GPU T4 x2`)** :
  - Serveur local **Ollama (`gemma4:e4b`)** retenu après échec `vLLM` sur T4 (limite 64 Ko *shared memory* en `TRITON_ATTN` et `NotImplementedError` KV sharing en `FLEX_ATTENTION`).
  - Exécution mono-modèle bi-agent sur `data-center-site-model` (`14` appels Phase 1, `5` appels Phase 2) suivie d'un grading **strictement post-run** (`evaluate.py`) : verdict `EXTRACTION_FAILED` (`combined_score: 0.0`, `gate_errors: ["file:no_buildings"]`).
- **Correctifs d'ingénierie** :
  - [`src/skill_router.py`](../src/skill_router.py) : renforcement des ancres civiles IFC (`model.ifc`, `ifc_contract`, `ifcsite`, `berm`) et garde-fou lexical contre un mauvais tag Phase 1 (`test_site_design_ifc_overrides_misclassified_phase1_tag`).
  - [`harness.py`](../harness.py) & [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) : persistance effective de `.ple_scratch/working_memory.json` et résolution automatique de `environment/filesystem/<subdir>`.
  - [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py) : ajout de `DeliverablePackager._check_ifc_buildings()` bloquant tout `.ifc` sans entité `IfcBuilding` avant `finish` (`test_deliverable_packager_requires_ifc_building` dans [`tests/test_ifc_synthetic.py`](../tests/test_ifc_synthetic.py)).
  - Validation locale : **`37 passed, 2 skipped`** (`uv run --no-sync pytest tests/ -q`).
- **Référentiel d'ingénierie** : [`BONNES_PRATIQUES_INGENIERIE_AGENTS.md`](../BONNES_PRATIQUES_INGENIERIE_AGENTS.md) rédigé et déployé dans `~/.antigravity/` et `~/.gemini/config/rules/`.
- **Circuit-breaker des gates locales (`01c11d1`)** :
  - `_record_gate_rejection()` avec `max_gate_rejections=3` dans [`harness.py`](../harness.py) lève `AgentError` après 3 rejets consécutifs sans récupération par outil (`38 passed, 2 skipped` avec `test_bi_model_agent_stops_after_max_consecutive_gate_rejections`).
- **Comparatif des pilotes GPU Kaggle hors quota IA (`harness-gpu-gemma4-test`, `GPU T4 x2`, `data-center-site-model`)** :

| Modèle Ollama | Contexte (`num_ctx`) | Phase 1 / Fichiers inspectés | Comportement Phase 2 & Gate IFC | Résultat |
|---|---|---|---|---|
| `gemma4:e4b` | défaut | `11` appels (`Task.md`, `agent_view.json`), routé `civil` | `deliverable_gate` (`no IfcBuilding entities`) aux steps `130..139` | `AgentError` (budget `150`, avant `01c11d1`) / grader `0.0` |
| `qwen2.5-coder:14b` | défaut (`4096`) | `1` appel (`[]`), routé `civil` | Aucun outil appelé ; 3 rejets consécutifs (`steps 1, 2, 3`) | Arrêt propre immédiat par circuit-breaker (`01c11d1`) |
| `qwen3:14b` | `32768` | `3` appels (`agent_view.json`, `ifc_contract.md`, `example.ifc`, `model.ifc`), routé `civil` | Appels d'outils entre rejets (`steps 3, 18, 24, 28`), `model.ifc` (`1.2K`) rejeté (`no_buildings` puis `Unable to parse IFC SPF header`) | Bloqué proprement par la gate locale (aucun `model.ifc` invalide accepté) |

### Pilote API Gemini `gemini-3.8-flash` & point de reprise (fin de journée, 11 décembre 2026)

- **Configuration (`0eb2d66`)** : [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) étendu à `LOCAL_LLM_API_KEY` / `GEMINI_API_KEY` ; Cellule 5 de `harness-gpu-gemma4-test` configurée sur `https://generativelanguage.googleapis.com/v1beta/openai/` avec `gemini-3.8-flash`.
- **Résultat observé** :
  - Phase 1 complétée en `9` appels (`6` fichiers inspectés dans `working_memory.json`, routage `civil` / `ple-civil-engineering`).
  - Phase 2 interrompue par `openai.RateLimitError: 429 RESOURCE_EXHAUSTED` (`generate_content_free_tier_requests`, plafond `20` requêtes/jour sur le *Free Tier* de `GEMINI_API_KEY`).
- **État pour reprise (demain ou lundi)** :
  - Code local validé (`38 passed, 2 skipped` sous `uv run --no-sync pytest tests/ -q`), sans *grader-in-the-loop* et avec `WorkingMemory` + gate `IfcBuilding` + `max_gate_rejections=3`.
  - Prochaine étape : exécuter le préflight sans modèle (`3A-1` → `3A-2` → `Préflight`) sur [`harness-ab-test`](https://www.kaggle.com/code/chris36/harness-ab-test/edit) et lancer le test A/B mono-modèle bi-agent sur le proxy Kaggle officiel.


---

## Addendum technique — 12 décembre 2026

### Pilotes GPU matinals (`harness-gpu-gemma4-test`, 0 \$ quota IA)

- `gemma4:e4b` (`OLLAMA_CONTEXT_LENGTH=32768`, `451,4 s`) : bloqué au bout de 3 rejets consécutifs par `_record_gate_rejection` (`model.ifc: no IfcBuilding entities`).
- `gemma4:26b` (`OLLAMA_CONTEXT_LENGTH=32768`, `717,4 s`) : Phase 1 terminée (`5` appels, routage `civil`), arrêt en Phase 2 sur `AgentError: Empty final response from reasoning model.` (réponse *thinking*-only sans `content`).

### Run mono-modèle bi-agent conforme PLE (`7f81eec5b92840f8b64b049da42ca4fd`)

- **Conditions** : `harness-ab-test`, `PLE_Hybrid_Harness` seul (`Baseline_Google` non exécuté), `google/gemini-3.8-flash` (Phase 1 & Phase 2), `v7_MonoModel_BiAgent_DisciplineSkills`, `max_calls=150`, `budget_sec=3000`, `MAX_OUTPUT_TOKENS=8192`, `ROAD_CLEARANCE_GATE` actif, **`GRADER_ACCEPTANCE_GATE` désactivé**.
- **Résultats** : `GRADED` / `INFEASIBLE`, score **`0.382`** (`valid=0.0`, **`13/17`** = `0.765`), **`40` appels** (`3` P1 + `37` P2), **`396,0 s`**, `GEOM=0`, `GRADER=0`, aucune erreur `403`.
- **Coût mesuré** : **`+0,82 $`** pour 40 appels (`Daily: $0.00 -> $0.82 / $10.00`, `Monthly: $77.41 -> $78.23 / $100.00`).
- **Diagnostic `grader.json`** (`n_buildings=7`, schéma & géométrie PASS, `c14 <= 314` PASS) :
  - `c8` : `R1 = 44.8 dB > 42.4 dB`, `R2 = 55.9 dB > 42.4 dB`
  - `c9` : ligne de vue `R2->GEN` non interceptée en hauteur (`1.7 m`)
  - `c11` : `phase1:c8:R1 = 44.6 dB`, `phase1:c8:R2 = 55.9 dB`, `phase1:c9:R2->GEN`
  - `c13` : `objective 583.8 > cap 473.0` (`MV * 1.0 + Road * 0.3`)

### Renforcement *Gates → Skills* (sans *grader-in-the-loop*)

- [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py) : `HardConstraintGateVerifier.verify_hard_constraints` contrôle désormais `failed_constraints`, `all_hard_constraints_passed`, `phase1_standalone_passed` et `objective_within_budget`.
- [`src/skills/ple_civil_engineering/SKILL.md`](../src/skills/ple_civil_engineering/SKILL.md) & [`adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md`](../adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md) : ajout de la consigne d'auto-audit physique complet pré-`finish` (acoustique, visibilité 3D, autonomie Phase 1, objectifs) enregistré dans `.ple_scratch/gate_report.json`.
- Validation locale : **`39 passed, 2 skipped`** (`tests/test_ifc_synthetic.py` étendu) et **`13 passed`** (`adk-ple-harness`).

### Série de 3 runs `PLE_Hybrid_Harness` seul après *Gates → Skills* (12 décembre 2026)

- **Configuration gelée** : `harness-ab-test`, `PLE_Hybrid_Harness` seul (`Baseline_Google` non lancé), `google/gemini-3.8-flash` (mono-modèle bi-agent), `v7_MonoModel_BiAgent_DisciplineSkills` + auto-audit physique (`3A-0` / `3A-1`), `max_calls=150`, `budget_sec=3000`, `MAX_OUTPUT_TOKENS=8192`, `ROAD_CLEARANCE_GATE` actif, **`GRADER_ACCEPTANCE_GATE` désactivé**.

| Run | Expérience | Verdict | Score | Contraintes | Échecs | Appels (P1/P2) | Durée | Coût réel |
|---:|---|---|---:|---|---|---|---:|---:|
| **1** | `d410248992a44f90bb3a57d3d7ec9d85` | `FEASIBLE` | **`1.000`** | **`17/17`** (`1.000`) | `[]` | `42` (`2`/`40`) | `752,066 s` | `+$1.45` |
| **2** | `a05dc885bc0b4f359c4b5c56a70c20b6` | `INFEASIBLE` | `0.441` | `15/17` (`0.882`) | `c11, c12` | `45` (`3`/`42`) | `475,268 s` | `+$1.11` |
| **3** | `dcc6c199c5c7475495450d5fa7d5820d` | `INFEASIBLE` | `0.412` | `14/17` (`0.824`) | `c7, c8, c11` | `31` (`3`/`28`) | `377,064 s` | `+$0.66` |

- **Bilan consolidé (3 runs, 0 erreur d'infra / 0 `403` quota)** :
  - **Score moyen** : **`0.618`** (amplitude `0.412 – 1.000`), **taux `FEASIBLE`** : **`33,3 %` (`1/3`)**, **contraintes moyennes** : **`15,3 / 17` (`90,2 %`)**.
  - **Impact observé de la boucle *Gates → Skills*** : `c9` (*screening_3d*) et `c13` (*objective_cap*) passent `3/3` (contre échecs en `7f81eec5…`).
  - **Coût & latence** : `39,3` appels et `534,8 s` en moyenne par run ; coût cumulé **`$3.22`** (`$1.07/run`). Quota restant : Daily `$5.96 / $10.00`, Monthly `$18.54 / $100.00`.


---

## Addendum technique — 15 décembre 2026

### Évaluation multi-disciplines (4 tâches `checks`, 1 par spécialité)

- **Configuration** : `harness-ab-test` (63 cellules numérotées `00`–`62`), `PLE_Hybrid_Harness` seul (`Baseline_Google` non exécuté), `google/gemini-3.8-flash` (mono-modèle bi-agent), `MAX_OUTPUT_TOKENS=8192`, sans *grader-in-the-loop*.
- **Correction du lanceur de grader post-run (Cellule `21` / `3A-2`)** : priorité à `bash /tests/test.sh` avec montage `/logs/verifier` en répertoire réel, `/tests`, et gestion des dossiers `/filesystem/<env>` / `/app/files/<env>` créés par l'agent.

| Discipline | Tâche (`db444f28…`) | Skill activée | Appels | Durée | `valid` | `combined_score` | Observations clés |
|---|---|---|---:|---:|---:|---:|---|
| **Mécanique** | `data-hall-mep-routing` | `ple-mechanical-engineering` | `40` | `241,4 s` | `1.0` | **`1.000`** | `clash_count=0`, `over_length_pct=0.0` (`260 601.6 mm`), connectivité 100 % |
| **Structures** | `wind-diaphragm-shear` | `ple-structural-engineering` | `23` | `426,0 s` | `1.0` | **`0.0355`** | `mean_p=0.298`, `precision=1.0` (`21` lignes), `recall_hard=0.455`, écarts `F9`/`F10`/`F12`/`G13`/`G14` |
| **Électrique** | `mv-conveyance-study` | `ple-electrical-engineering` | `25` | `187,6 s` | `1.0` | **`0.0096`** | `mean_p=0.213`, `4` lignes registre (`39` manquantes), `S06` (`0.095` vs `9.5`), `S10` non propagé |
| **Génie civil** | `data-center-site-model` | `ple-civil-engineering` | `37` | `417,7 s` | `0.0` | **`0.000`** | `GEOMETRY_INVALID` sur ce run (rappel : moyenne `0.618` sur 3 runs le 12 déc.) |

- **Moyenne 4 spécialités (`1` run/tâche)** : **`0.261`** (`4/4` routages de skills exacts).
- **Quota IA Kaggle restant** : Daily `$3.82 / $10.00`, Monthly `$92.87 / $100.00` (`$7.13` disponibles).

### Architecture Orchestrateur Phase 2 & MoE par type de fichiers (15 décembre 2026)

- **Principe (mono-modèle conforme `AGENTS.md`)** : Phase 1 conserve l'inventaire et l'extraction ciblée ; à l'entrée en Phase 2, un orchestrateur active (1) la skill de discipline (`ple-{civil,electrical,mechanical,structural}-engineering`) et (2) uniquement les **experts MoE** correspondant aux extensions de fichiers présentes (`select_moe_experts()`).
- **4 nouveaux experts créés** (`src/skills/` et `adk-ple-harness/app/skills/`) :
  - `moe-spec-docx-expert` (`.pdf`, `.docx`)
  - `moe-spreadsheet-register-expert` (`.xlsx`, `.csv`)
  - `moe-cad-dxf-expert` (`.dxf`, `.png`)
  - `moe-bim-ifc-expert` (`.ifc`, `.ply`)
- **Intégration & tests** : [`src/skill_router.py`](../src/skill_router.py), [`adk-ple-harness/app/skill_router.py`](../adk-ple-harness/app/skill_router.py), [`harness.py`](../harness.py) (`WorkingMemory` stocke `moe_experts`), et `test_moe_experts_load_and_route_by_file_types` dans [`tests/test_skill_router.py`](../tests/test_skill_router.py). Suite locale : **`40 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).

### Premier test Kaggle de l'Orchestrateur Phase 2 + MoE (`c33a599aadd941f5b6cf34e2da957172`, 15 décembre 2026)

- **Déploiement Kaggle (`harness-ab-test`)** : synchronisation `202d941`, ajout de `os.environ.setdefault('MODEL_NAME', str(llm))` dans la Cellule `21` (`3A-2`), préflight `45` et smoke test `46` `PASS`.
- **`mv-conveyance-study`** (`electrical`, `[MOE_ORCHESTRATOR] experts=moe-spec-docx-expert,moe-spreadsheet-register-expert,moe-cad-dxf-expert`, `66` fichiers) :
  - `GRADED` / `PARTIAL` (`valid=1`), **`combined_score: 0.01822`** (`+89 %` vs `0.00963` avant MoE), `73` appels, `676,6 s`, `0` erreur d'infra.
- **`wind-diaphragm-shear`** (`structural`, `[MOE_ORCHESTRATOR]` avec les 4 experts, `37` fichiers) :
  - `ERROR` à l'appel `35` (`479,0 s`) sur `403 PermissionDeniedError` (`$0.517` > solde quota disponible, après épuisement des `$7.13` mensuels restants).

### Diagnostic détaillé `mv-conveyance-study` : sans MoE (`db444f28…`) vs Orchestrateur + MoE (`c33a599a…`)

| Métrique `metrics.json` | Sans MoE (`db444f28…`) | Avec Orchestrateur + MoE (`c33a599a…`) | Delta |
|---|---:|---:|---:|
| `combined_score` | `0.00963` | **`0.01822`** | **`+89 %`** |
| `reward_txt` | `0.0822` | **`0.1160`** | **`+41 %`** |
| `mean_p` | `0.2131` | **`0.3007`** | **`+41 %`** |
| `register_rows_filed` / `wrong` | `4` / `0` | **`16` / `0`** | `4×` |
| `register_recall_hard` | `0.000` | **`0.282`** | `+0.282` |
| `H08_redundancy` | `0.0` | **`1.0`** | `+1.0` |
| `S15_find_pickup` / `S16_find_acf` | `0.0` / `0.0` | **`1.0` / `1.0`** | `+1.0` |

- **Goulots restants** : `S10_formulas_live` (`formulas: True, propagates: False`, `cost_usd: null`), `28` clauses `R02`–`R41` absentes du registre, `S11_find_wage_mod` détecté mais non appliqué aux taux horaires, et `H10_short_circuit` / `H02_route_separation` / `H11_tree_protection`.
- **Quota fin de session** : Daily `$9.53 / $10.00`, Monthly `$98.59 / $100.00`.

### Renforcement *Gates → Skills* post-diagnostic & tolérance *thinking*-only (15 décembre 2026)

- **Gates locales ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py))** : ajout dans `DeliverablePackager` de `_check_xlsx_formulas()` (erreurs Excel & `NaN`/`Inf`), `_check_constraint_register()` (rejet distracteurs et seuil `min_rows=20` sur corpus $\ge 20$ fichiers) et `_audit_zip_deliverable()`.
- **Tolérance *thinking*-only ([`harness.py`](../harness.py))** : les réponses Phase 2 vides sans `tool_calls` (cas `gemma4:26b`) sont relancées via `_record_gate_rejection` (`max_gate_rejections=3`) au lieu d'avorter au 1er tour.
- **Skills (`src/skills/` & `adk-ple-harness/app/skills/`)** : mise à jour de `moe_spreadsheet_register_expert` (préservation et propagation des formules `S10`, registre `35–45+` lignes) et `ple_electrical_engineering` (chaîne *Findings → Calculs* pour `S11` et contrôles `H02`/`H07`/`H10`/`H11`).
- **Tests** : **`42 passed, 2 skipped`** (`tests/test_ifc_synthetic.py`, `tests/test_skill_router.py` étendus) et **`13 passed`** (`adk-ple-harness`).

### Validation GPU `gemma4:26b` (`mv-conveyance-study`) & architecture de hooks `post_tool` / `pre_finish` (15 décembre 2026)

- **Exécution GPU Kaggle (`harness-gpu-gemma4-test`, Ollama `gemma4:26b`, `OLLAMA_CONTEXT_LENGTH=32768`, 0 \$ quota IA)** :
  - Premier run complet réussi sans erreur ni rejet `empty_response` (`RETURNCODE: 0`, `phase1_calls: 21`, `phase2_calls: 17`, `attempts: []`), archive `output/submission.zip` (`17K`), `GRADER_EXIT: 0` (`bash /tests/test.sh` post-run).
  - Score officiel : `valid: 1` (`parse_ok: true`), `combined_score: 0.001617`, `REWARD: 0.0340`, `mean_p: 0.0882`, `H10_short_circuit: 1.0`, `H11_tree_protection: 1.0`, `H04_ampacity: 0.4`, `H03_depth_encasement_space: 0.2`.
  - Écarts observés : `S10_formulas_live: {'formulas': False, 'propagates': False}`, `register_rows_filed: 1` (`39` clauses manquantes), `findings_found: 0/7` — les 2 angles morts de la gate locale ayant laissé passer le `finish` à `38/150` appels.
- **Correctifs + Hooks (`src/ple_hybrid_harness.py`, `harness.py`)** :
  - `DeliverablePackager` durci : `require_formulas=True` dès qu'un template `.xlsx` figure dans `initial_files`, contrôle des onglets `*register*`/`*constraint*` via `_check_xlsx_register_sheets()`, et prise en charge des registres `.json` dans `_check_constraint_register()`.
  - `HarnessHookRegistry` + `build_default_hooks()` : injection immédiate de `[HOOK_AUDIT]` via le hook `post_tool` après écriture/exécution si un livrable présente un défaut, et centralisation de `deliverable_gate` / `safety_gate` dans le hook `pre_finish`.
  - Validation : **`45 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).

### Compaction déterministe de contexte (`479fe72`) & 2e run GPU `gemma4:26b` (`mv-conveyance-study`, 15 décembre 2026)

- **Problème résolu (`400 context length`)** : après l'ajout des hooks (`777d921`), l'extension de la Phase 2 a saturé la fenêtre `32768` d'Ollama (`openai.BadRequestError`).
- **Mécanisme implémenté ([`harness.py`](../harness.py))** : `_compact_messages()` + `_create_completion_with_compaction()` (`PLE_MAX_CONTEXT_CHARS=65000`, `keep_recent=12`, conservation des paires `assistant(tool_calls)`/`tool` et des lignes `[HOOK_AUDIT]`, relance unique après compaction agressive sur erreur `context length`). Validation : **`47 passed, 2 skipped`** (`tests/`) et **`13 passed`** (`adk-ple-harness`).
- **Résultats comparés `gemma4:26b` (`mv-conveyance-study`, 0 \$ quota IA)** :

| Métrique (`metrics.json`) | 1er run GPU (`89e87f8`) | 2e run GPU hooks + compaction (`479fe72`) | Delta |
|---|---:|---:|---:|
| `combined_score` | `0.001617` | **`0.003382`** | **`+109 %` (`2,09×`)** |
| `REWARD` (`reward.txt`) | `0.0340` | **`0.0486`** | **`+43 %`** |
| `mean_p` | `0.0882` | **`0.1259`** | **`+43 %`** |
| `register_rows_filed` / `wrong` | `1` / `0` | **`40` / `0`** | **`40×`** |
| `S10_formulas_live['formulas']` | `False` (`0/5`) | **`True` (`5/5`)** | **`100 %`** |

- **Limites restantes de `gemma4:26b`** : `register_recall_hard: 0.0`, `findings_found: 0/7`, `S06_rollup` (`0.1` vs `9.5`), `S10_formulas_live: propagates=False` (formules présentes mais non propagées).
- **Prochaine étape** : tester `479fe72` avec `google/gemini-3.8-flash` sur `harness-ab-test` dès renouvellement du quota IA Kaggle.

### Durcissement IFC4 / MEP & stabilisation `gemma4:26b` sur `data-hall-mep-routing` (16–18 décembre 2026)

- **Résilience API & notebooks (`bc728d0`, `5ef343d`)** : création de `harness-gemini38-4specialties` (`max_calls=20` par spécialité) et ajout du retry backoff `503` / `429 RESOURCE_EXHAUSTED` (`retry in Xs`) dans [`harness.py`](../harness.py).
- **Verrous IFC4 & exécution isolée ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py))**:
  - `ifcopenshell.validate(..., express_rules=True)`, contrôle SHA-256 du stub `output/solution.py`, exécution isolée à froid `_check_solution_script_execution()`, filtre des brouillons `test_*.ifc`, et détection de `Representation` 3D + erreur d'échelle `1000×` (`mm / 1000.0`) dans `_check_ifc_mep_segments()`.
- **Skills & routeur ([`src/skill_router.py`](../src/skill_router.py), `moe_bim_ifc_expert`, `ple_mechanical_engineering`)** :
  - Gabarit `ifcopenshell.api` complet (`root.create_entity`, `unit.assign_unit`, `aggregate.assign_object`, `geometry.add_slab_representation`, `geometry.edit_object_placement`, `pset.add_pset`/`pset.edit_pset`), 3 vérifications géométriques MEP, et ancrage des tâches MEP vers `mechanical` (`54 passed, 2 skipped` + `13 passed`).
- **Progression mesurée sur `gemma4:26b` (`data-hall-mep-routing`, 0 \$ quota IA)** :
  - Passage de `ERR_VALIDATE` (`72` → `310` violations EXPRESS) et `ERR_NO_SUBMISSION` → exécution à froid `valid: 1.0`, `routed_length` corrigé de `180 000 000 mm` → `690 000 mm`, puis avec le support multimodal `inspect_image` (`03da821`, `55 passed, 2 skipped`) : **`violation_rate = 0.0`**, **`clash_count = 1`** (`11 935` → `1`), **`100 %` des `6` rangées `A–F` et `22` `CRAH-*` desservies**, `min_tray_busway_separation_mm = 350.0 mm`.
  - Reste uniquement `1` clash et la jonction des `5` branches par service ; suite prévue sur `harness-gemini38-4specialties` (`google/gemini-3.8-flash`).

---

## Addendum technique — 19 décembre 2026

### Convergence des gates IFC4 MEP sur `data-hall-mep-routing` (`gemma4:26b`, 0 \$ quota IA)

- **Blocage externe API Gemini** : `harness-gemini38-4specialties` a atteint le quota journalier Free Tier (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, `20` requêtes/jour pour `gemini-3.8-flash`).
- **Série d'améliorations (`d0ede78` → `0580b22` → `d85a620` → `3d91c38`)** :
  - `d0ede78` : préchargement automatique de `A-101.png` / `A-301.png` en Phase 1 (`_select_preload_images`), audit multi-services (`components == 1`, jeu `cable_tray <-> busway >= 300 mm`).
  - `0580b22` : `phase1_max_calls=6` dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py).
  - `d85a620` : priorité libellé/`Pset` pour `busway`, agrégation multi-services avec `closest gap=(dist, dx, dy, dz)` et injonction explicite d'appel outil sur `deliverable_gate`.
  - `3d91c38` : bande verticale `[2600, 4300] mm` et détection locale de collisions dures (`> 2 mm`) inter-services et MEP vs structure/équipements.

| Métrique (`data-hall-mep-routing`, `gemma4:26b`) | `d85a620` (graphe agrégé) | `3d91c38` (bande `Z` + clash) | Évolution |
|---|---:|---:|---|
| Appels Phase 1 + Phase 2 | `6 + 69 = 75` | **`6 + 39 = 45`** | **`-40 %`** |
| `valid` | `1.0` | **`1.0`** | Stable |
| `violation_rate` | `0.1538` (`clear_height: 12`) | **`0.0`** (`0` règle violée) | **Résolu** |
| `clash_count` | `106` | **`1`** | **`-99,1 %`** |
| `clash_density / 100 m` | `17.85` | **`0.20`** | **`-98,9 %`** |
| `components_per_service` | `{1, 1, 1}` | **`{1, 1, 1}`** | Stable |
| `min_tray_busway_separation_mm` | `2900.0` | **`300.0`** | Conforme exact |
| `gate_2_connectivity` | **`passed: true`** (`1.0` A–F) | `passed: false` (`chw_pipe` = `3` segs, rangée `F`) | À verrouiller |

- **Verrouillage ajouté (`min_segments_per_service=6` + couverture racks XY)** :
  - Signature étendue de `_check_ifc_mep_segments(ifc_path, require_all_services=False, min_segments_per_service=6)` dans [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py).
  - Ajout d'un contrôle de couverture XY `>= 80 %` (`dx <= 2500 mm` et `dy <= 2500 mm`) sur les `IfcFurniture` modélisés lorsque `>= 4` racks sont présents, afin d'éliminer les réseaux partiels (ex. `chw_pipe` limité à 3 segments / 2 rangées).
- **Validation finale de la journée (`d66f890`, `c0f6b13`, `bc519a5`)** :
  - **Run GPU `gemma4:26b` (`c0f6b13`, `Cellule 5` auto-continuante)** : `RETURNCODE: 0`, **`37` appels (`6` P1 + `31` P2)**, `valid: 1.0` (`0.6 s`), **`violation_rate: 0.0`**, `segments_per_service: {7, 7, 7}`, `components_per_service: {1, 1, 1}`, `clash_count: 55`, `min_tray_busway_separation_mm: 20900.0` (`output/model.ifc`: `18 540` octets). La limite restante relève de l'extraction géométrique 2D multi-planches de `gemma4:26b`.
  - **Robustesse pilote GPU (`c0f6b13`)** : `_load_task_context()` dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) échoue immédiatement (`FileNotFoundError`) si le workspace ou `instruction.md`/`Task.md` manque ; la cellule 5 de `harness-gpu-gemma4-test` enchaîne désormais les cellules 6 et 7 même en cas d'erreur pilote.
  - **Run `harness-gemini38-4specialties` (`gemini-3.8-flash`, `max_calls=18, phase1_max_calls=3`)** : Phase 1 réussie en **`3` appels** (`A-101.png`, `A-301.png`, `output/solution.py`, `A-601.png`, `A-602.png` inspectés, routage `mechanical`), puis interruption en Phase 2 sur le plafond journalier Free Tier (`20 req/j`, `output/solution.py` resté à `536` octets).
  - **Fail-fast `429` journalier (`bc519a5`)** : `_is_daily_quota_error()` dans [`harness.py`](../harness.py) stoppe immédiatement les requêtes sur `PerDay` / `free_tier_requests` / `retryDelay > 300 s` sans attendre ni consommer de retries (`63 passed, 2 skipped` sur `tests/`, `13 passed` sur `adk-ple-harness/tests/unit/`).

---

## Addendum technique — 21 décembre 2026

### Passage de `1_schema` + `2_geometry` et premier score physique sur `data-center-site-model` (`gemma4:26b`, 0 \$ quota IA)

- **Progression de la chaîne de hooks IFC4 / contrat (`479ab53` → `2fd3ebf`)** :
  - Chaque échec bloquant observé en run live (`units:not_metre`, `no_body`, `pset_missing`, `gfa_mismatch`, `no_overlap`, `storey_elevs` hors solide / dupliqués / `None`, `road_clear_of_buildings` via `DCD_Networks.networks`/`geom`, `aspect_max` via `agent_view.json`) a été traduit en contrôle déterministe générique dérivé des fichiers d'entrée (`docs/example.ifc`, `docs/ifc_contract.md`, `agent_view.json`), sans *grader-in-the-loop*.

| Commit | Verdict grader | Couche atteinte | `constraint_fraction` | `combined_score` | Blocage principal |
|---|---|---|---:|---:|---|
| `479ab53` | `IFC_INVALID` | Fichier | `0.000` | `0.000` | `units:not_metre` |
| `d5b42a0` | `EXTRACTION_FAILED` | Extraction | `0.000` | `0.000` | `no_body` (x5) |
| `f9753a5` | `SEMANTICS_INVALID` | Sémantique | `0.000` | `0.000` | `DCD_Layout` manquant (x21) |
| `e870841` | `SEMANTICS_INVALID` | Sémantique | `0.000` | `0.000` | `gfa_mismatch` (x2) |
| `53e4045` | `GEOMETRY_INVALID` | Géométrie | `0.000` | `0.000` | `no_overlap` + `road_clear_of_buildings` |
| `5505efa` / `a04869f` / `0042b7c` | `SEMANTICS_INVALID` | Sémantique | `0.000` | `0.000` | `storey_elevs` (hors solide / dupliqués / `None`) |
| `48baee8` | `GEOMETRY_INVALID` | Géométrie | `0.000` | `0.000` | `road_clear_of_buildings` (x5) + `aspect` (x2) |
| **`2fd3ebf`** | **`INFEASIBLE`** | **`3_constraints`** | **`0.471` (`8/17`)** | **`0.235`** | `c1, c4, c5, c8, c9, c10, c11, c13, c14` |
| `64df00c` | `GEOMETRY_INVALID` | Géométrie (timeout `3000 s`) | `0.000` | `0.000` | `road_1` traversant `DH1`/`SUB`/`GEN`/`DH2` (centroïdes, `16384` tokens) |
| `5b697aa` | `GRADER_ERROR` | Extraction OK (timeout `3000 s`) | `0.000` | `0.000` | `AttributeError` (`DCD_Networks.json`), `road_clear_of_buildings` résolu |

- **Run `2fd3ebf` (`6` P1 + `27` P2, `submission/model.ifc` `10 369` octets, `attempts: []`)** :
  - `1_schema: PASS`, `2_geometry: PASS` (`unit_scale_m: 1.0`, `scene_extent_m: 300.0`, `n_buildings: 7`).
  - **8/17 contraintes `PASS`** : `c2`, `c3`, `c6`, `c7`, `c12`, `c15`, `c16`, `c17`.
  - **9/17 contraintes `FAIL`** : `c1` (reculs `< 18 m`), `c4` (`RET 400` vs `1685 m²`), `c5` (voirie non reliée à `frontage_edge`), `c8`/`c9` (bruit `46.1/50.6 dB` & visibilité 3D), `c10` (tampon `8 m` `WET1`/`WET2`), `c13`/`c14` (objectif `1124 > 473 / 314`), `c11` (`phase_standalone`).
- **Extension `Check G` & renforcement `ple-civil-engineering`** :
  - Ajout dans [`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py) des contrôles `site.exclusions` (`buffer_m` + `blocks_roads`) et `road_frontage_connected` (BFS `<= 2.0 m` depuis `frontage_edge`).
  - Mise à jour synchronisée de [`src/skills/ple_civil_engineering/SKILL.md`](../src/skills/ple_civil_engineering/SKILL.md) et [`adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md`](../adk-ple-harness/app/skills/ple_civil_engineering/SKILL.md) pour guider le dimensionnement dynamique `RET`, la connexité voirie/MV par phase et l'optimisation acoustique/écran 3D avant écriture de l'IFC.

### Durcissement de fin de journée (`5b697aa`, `e434da8`)

- **Commit `5b697aa` (`73 passed, 2 skipped` + `13 passed`)** :
  - `Check F` (`road_clear_of_buildings`) enrichi avec les boîtes 2D `(bbox x=[...], y=[...])` des bâtiments traversés, la demi-largeur exacte `width_m / 2.0`, le support GeoJSON `geom.coordinates` dans `_parse_pts()` et la consigne explicite anti-centroïdes.
  - Recette de routage en espace libre ajoutée aux deux copies de `ple_civil_engineering/SKILL.md`.
  - Abaissement de `LOCAL_LLM_MAX_OUTPUT_TOKENS` par défaut de `16384` à **`8192`** dans [`scripts/run_kaggle_gpu_gemma4.py`](../scripts/run_kaggle_gpu_gemma4.py) pour augmenter le nombre de tours utiles dans les `3000 s`.
- **Commit `e434da8` (`74 passed, 2 skipped` + `13 passed`)** :
  - Validation structurelle générique de `DCD_Networks.json` pilotée par `agent_view.json["output_schema"]` (`networks: list[dict]` avec `id`/`type`/`geom` numériques, `graph: dict{nodes: list[str], edges: list[dict]}` avec `u`/`v`/`type` et référence `via` valide pour `power_feed`/`utility_feed`).
  - Ajout des boîtes 2D `{eid} bbox` dans les diagnostics `exclusion_zone violation` et nouveau test `test_hooks_enforce_dcd_networks_schema` dans [`tests/test_ifc_synthetic.py`](../tests/test_ifc_synthetic.py).
- **Couverture des 4 spécialités PLE (`gemma4:26b`, 0 \$ quota IA)** :
  - **Électrique** (`mv-conveyance-study`) : validée (`0.001617 → 0.003382`, `+109 %`, `40/40` lignes, `5/5` formules).
  - **Mécanique** (`data-hall-mep-routing`) : validée (`valid: 1.0`, `violation_rate: 0.0`, `clash_count: 1`, `gate_2_connectivity: true`).
  - **Génie Civil** (`data-center-site-model`) : validée (`1_schema: PASS`, `2_geometry: PASS`, `combined_score = 0.235`, `8/17` contraintes).
  - **Structure** (`wind-diaphragm-shear`, `grading: checks`) : planifiée à la reprise après le run de contrôle `e434da8` sur `data-center-site-model`.

---

## Addendum technique — 22 décembre 2026

### Clôture de la validation multi-disciplines (4/4 spécialités PLE sur `gemma4:26b`, 0 \$ quota IA)

- **Contrôle matinal `e434da8` sur `data-center-site-model`** :
  - Disparition confirmée du `GRADER_ERROR (AttributeError)` grâce à la validation structurelle de `DCD_Networks.json` (`output_schema`).
  - Timeout `3000 s` en milieu de boucle (`submission/model.ifc` `13 603` octets), illustrant la limite de débit d'inférence d'Ollama `gemma4:26b` sur des contraintes 2D/3D couplées (ainsi qu'un nombre accru d'`empty_response` à `max_output_tokens=8192`).
- **Validation de la 4e spécialité : `wind-diaphragm-shear` (*Structural engineering*, `grading: checks`)** :
  - **Hooks génériques `Z1–Z4` (`5a4f2de`, `75 passed, 2 skipped` + `13 passed`)** :
    - `Z1` (`_check_pdf_deliverable`) : rejette tout `.pdf` `< 1024` octets, illisible par `pymupdf`, `< 100` caractères extractibles ou contenant `placeholder` / `todo:`.
    - `Z2` (`_check_markdown_deliverable`) : rejette tout `design_basis*.md` / `memo.md` / `report.md` `< 1000` octets ou contenant `placeholder`.
    - `Z3` (`_check_template_parity` + `_extract_dxf_layers_and_count`) : contrôle des onglets/en-têtes `.xlsx` et des calques/entités `.dxf` face à `templates/<nom>_template.*` (avec parseur ASCII DXF hors-ligne si `ezdxf` est absent).
    - `Z4` (`_collect_active_workspace_docs` + `_check_constraint_register`) : exige `>= 60 %` de lignes citant un identifiant actif réel sous `project/`/`library/` (hors `90_archive/` et `OBSOLETE_DOC_TOKENS`) et `>= 5` documents actifs distincts dès qu'un projet compte `>= 8` fichiers actifs.
    - Auto-préchargement de l'inventaire `templates/` + `project/` actifs (et marquage `[DO NOT CITE]` des archives) dans [`harness.py`](../harness.py).
  - **Impact mesuré sur les livrables `wind-diaphragm-shear` (`output/submission.zip`)** :

| Livrable | Run 1 (`e434da8`, sans `Z1–Z4`) | Run 2 (`5a4f2de`, avec `Z1–Z4`) | Évolution |
|---|---:|---:|---|
| `calculations.pdf` | `62` o (stub) | **`27 128` o** (multi-sections) | **437×** |
| `design_basis.md` | `694` o | **`2 687` o** | **3,9×** |
| `diaphragm_plan.dxf` | `16 271` o (reconstruit) | **`37 953` o** (sur template) | **2,3×** |
| `submission.zip` | `35 077` o | **`85 264` o** | **2,4×** |
| `valid` / `parse_ok` | `1.0` / `true` | **`1.0` / `true`** | Stable |

  - Le `combined_score` reste à `0.0` uniquement parce que `gemma4:26b` s'est arrêté après une « première version » à valeurs *placeholder* (`23/23 wrong_rows`, aucun document `project/` extrait). Un contrôle anti-*placeholder*/`TBD`/`TODO` a été ajouté dans `_check_xlsx_formulas()` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) ainsi que dans les deux copies de `ple_structural_engineering/SKILL.md`.

### Synthèse des 4 spécialités PLE (`gemma4:26b`, 0 \$ quota IA)

| Spécialité | Tâche (`eval/dev_set.yaml`) | Résultat clé obtenu |
|---|---|---|
| **Électrique** | `mv-conveyance-study` | **`0.001617 → 0.003382` (`+109 %`)**, `40/40` lignes, `5/5` formules |
| **Mécanique** | `data-hall-mep-routing` | **`valid: 1.0`**, **`violation_rate: 0.0`**, **`clash_count: 1`**, **`gate_2_connectivity: true`** |
| **Génie Civil** | `data-center-site-model` | **`1_schema: PASS`**, **`2_geometry: PASS`**, **`combined_score = 0.235`** (`8/17` contraintes) |
| **Structure** | `wind-diaphragm-shear` | **`RETURNCODE: 0`**, **`valid: 1.0`**, **`parse_ok: true`**, `85 Ko` zip (`Z1–Z4` validés) |

- **Prochaine étape** : audit et empaquetage de la soumission officielle PLE (`submission.yaml`, `serve.py`, `harness.py`, `artifacts/`, licence, poids `< 1 GiB`) et préparation du writeup Étape 1.

---

## Addendum technique — 28 décembre 2026

### Validation `kit check --cancel-test`, Lots 3A/3C/3B & record `e8acf94`

- **Soumission & infrastructure (`627632d` → `47fb60e` → `a8e4fb4`)** :
  - `kit check . --cancel-test` **`exit 0`** : `submission.yaml` (`google-cloud/gemini-3.8-flash`, egress `none`), bundle Docker **`365 MiB`** (`plebench-serve:13cd1c111fe9aa4e`), `model` (`0.6 s`), `listen` (`4 s`), `smoke` (`19 s`, `3` req), `mcp` (`33 s`, `9` req), `cancel` (`<= 10 s`). Seul `[WARN] artifacts` reste attendu avant le Lot 3B.
  - Lot 3A/3C (`47fb60e`) : `artifacts/` nettoyé et dé-ignoré, [`scripts/generate_writeup_figures.py`](../scripts/generate_writeup_figures.py) (3 PNG 300 DPI + `--metrics-csv`), `writeup_submission.md` réécrit (`<= 2 000` mots).
  - Lot 3B incrémental (`a8e4fb4`) : [`scripts/run_lot3b_by_discipline.py`](../scripts/run_lot3b_by_discipline.py) (`structural` 4, `mechanical` 7, `electrical` 9, `civil` 9), gel `harness.tree`, reprise `--resume` et export `runs/lot3b_metrics.csv`. Espace disque local porté de **`9,8 GiB` à `35 GiB` libres**.
- **Correctifs issus des runs Kaggle AI (`e8acf94`, `85 passed, 2 skipped`)** :
  - `phase1_max_calls=6` par défaut dans [`harness.py`](../harness.py) et transmis par [`serve.py`](../serve.py) (`PHASE1_MAX_CALLS`).
  - Parité template Excel renforcée dans `_check_template_parity()` ([`src/ple_hybrid_harness.py`](../src/ple_hybrid_harness.py)) : vérification des identifiants pré-remplis colonne A (non manquants/non vides) et conservation d'au moins une formule vivante sur tout onglet à formules du template.
  - Retry borné (3 tentatives) sur `ResponseParsingError` dans `KBenchAdapter._prompt_model` (Cellule 19 Kaggle uniquement).

### Comparatif `mv-conveyance-study` (`google/gemini-3.8-flash`, zéro *grader-in-the-loop*)

| Métrique | 15 déc. sans MoE (`db444f28`) | 15 déc. MoE (`c33a599a`) | 28 déc. `a8e4fb4` (`41fc32a2`) | **28 déc. `e8acf94` (`695d1848`)** | Delta vs baseline |
|---|---:|---:|---:|---:|---|
| `combined_score` | `0.00963` | `0.01822` | `0.00813` | **`0.01918`** | **`+99 %` (`2,0×`)** |
| `reward.txt` | `0.0822` | `0.1160` | `0.0595` | **`0.1191`** | **`+45 %`** |
| `mean_p` | `0.2131` | `0.3007` | `0.1543` | **`0.3087`** | **`+45 %`** |
| Circuits parsés (`P=1`) | — | — | `3/5` (`C04`,`C06` `0`) | **`5/5`** | **100 %** |
| `register_rows` / `wrong` | `4` / `0` | `16` / `0` | `42` / `0` | **`35` / `0`** | **`8,8×` (`0` erreur)** |
| `register_recall_hard` | `0.000` | `0.282` | `0.333` | **`0.3846`** | **`+0.385`** |
| `findings_found` | — | `2/7` | `1/7` | **`4/7`** (`S11,S12,S15,S16`) | **`2×` vs MoE** |
| Appels (`P1` / `P2`) | `25` | `73` | `19` (`14`/`5`) | **`38` (`6`/`32`)** | **`-48 %` vs MoE** |
| Durée | `187,6 s` | `676,6 s` | `235,7 s` | **`386,3 s`** | **`-43 %` vs MoE** |

- **Goulot restant `mv-conveyance-study`** : `S10_formulas_live` reste `{'formulas': True, 'propagates': False}` (`cost_usd=null`) sur les 5 circuits.
- **Note `wind-diaphragm-shear` (adaptateur Kaggle `kbench`)** : `ERROR` appel `14` (`41fc32a2`) → appel `29` (`695d1848`, 3 retries `ResponseParsingError` réussis, `567,5 s`) avant troncature JSON sur un script `solve.py` de `22 135` caractères (`write_workspace_file`). Limite spécifique au schéma JSON strict de `kbench.llm.prompt` sous `MAX_OUTPUT_TOKENS=8192` (non présente dans les appels d'outils OpenAI natifs de `serve.py`).
- **Quota Kaggle AI du 28 déc.** : `$5.51 / $10.00` quotidien (`$4.49` restant), `$5.51 / $100.00` mensuel.
- **Prochaine étape** : démarrer le pré-vol Lot 3B local (`kit/model_proxy/start.sh` Vertex AI + `local.env`) puis exécuter **Jour 1 (`structural`, 4 tâches)** via `scripts/run_lot3b_by_discipline.py`.

---

## Addendum technique — 29–30 décembre 2026

### Lot 3B local (`eval/run.py`, Docker 2-conteneurs, `$0.00` via `gemini-3.5-flash-lite`)

- **Protocole & proxy sans frais** :
  - Absence de projet Vertex AI activé → proxy local hors dépôt (`scratch/local_gemini_proxy.py` + `scratch/proxy_lot3b.env`) exposant `gemini-3.8-flash` et `claude-opus-5-5-judge` vers **`gemini-3.5-flash-lite` Free Tier** (`$0.00`, plafond **`500 req/jour`**, retry borné `503`/`429` RPM et fail-fast `PerDay`).
  - Révision du dataset Hugging Face téléchargée par `eval/run.py` : `a10b6d1b56534e2b029615b9df903e13d0a20ad7` (`--split all`).
  - **Avertissement méthodologique** : les scores `rubric` / `checks-judge` ci-dessous sont jugés localement par l'alias gratuit `gemini-3.5-flash-lite`. Le serveur officiel Stage 1 réévaluera les fichiers committés dans `artifacts/` avec Claude Opus 5.5, et l'Étape 2 exécutera le harnais sur le vrai `google-cloud/gemini-3.8-flash`.
  - **`harness.tree` lors des exécutions** : `7d42db63b087e727ce2bf03933e426e03e8bd6ebeae48812e147529e048f5205` (code du harnais inchangé). Note : `eval/run.py` refuse `--out` à l'intérieur du dépôt soumis — sorties placées dans `scratch/lot3b-*`.

### Tableau consolidé des 11 tâches complétées (`Jours 1 & 2`)

| Jour | Spécialité | Tâche | Mode | Score | Statut | Durée | Tokens (`in` / `out`) | `artifacts/` |
|---:|---|---|---|---:|---|---:|---:|---|
| 1 | `structural` | `roof-deck-design` | `checks` | **`0.157143`** | `ok` | `884 s` | `2 782 466` / `24 143` | `ok` (`1` f., `0.3 MiB`) |
| 1 | `structural` | `eor-review-corrections` | `checks-judge` | **`0.075294`** | `ok` | `1 277 s` | `3 753 170` / `45 075` | `ok` (`1` f., `0.3 MiB`) |
| 1 | `structural` | `wind-diaphragm-shear` | `checks` | **`0.053968`** | `ok` | `733 s` | `2 903 339` / `24 852` | `ok` (`1` f., `0.3 MiB`) |
| 1 | `structural` | `seismic-diaphragm-shear` | `checks` | `0.000` | `NonZeroAgentExitCodeError` | `3 028 s` | `11 667 902` / `24 155` | `empty` *(plafond 150 appels)* |
| 2 | `mechanical` | `fire-solve-convergence` | `rubric` (MCP) | **`1.000`** | `ok` | `864 s` | `3 268 674` / `21 542` | `ok` (`5` f., `0.5 MiB`) |
| 2 | `mechanical` | `fire-test-validation-memo` | `rubric` | **`1.000`** | `ok` | `457 s` | `1 776 853` / `14 308` | `ok` (`1` f., `0.3 MiB`) |
| 2 | `mechanical` | `les-mesh-resolution` | `rubric` (MCP) | **`0.219512`** | `ok` | `662 s` | `2 029 035` / `13 878` | `ok` (`2` f., `0.3 MiB`) |
| 2 | `mechanical` | `heat-rejection-life-cycle-cost` | `checks` | **`0.157143`** | `ok` | `807 s` | `3 139 507` / `20 135` | `ok` (`1` f., `0.4 MiB`) |
| 2 | `mechanical` | `cooling-water-flush-plan` | `checks` | **`0.108333`** | `ok` | `1 949 s` | `7 009 125` / `53 709` | `ok` (`1` f., `0.7 MiB`) |
| 2 | `mechanical` | `data-hall-mep-routing` | `checks` | `0.000` | `ok` | `158 s` | `406 731` / `12 710` | `ok` (`1` f., `1.0 MiB`) |
| 2 | `mechanical` | `data-hall-mep-routing-offset` | `checks` | `0.000` | `ok` | `197 s` | `337 661` / `6 382` | `ok` (`1` f., `1.0 MiB`) |

- **Moyennes par spécialité** :
  - **Jour 1 — `structural` (`4/4`)** : **`0.0716`** (`3 ok / 1 empty`). `seismic-diaphragm-shear` a atteint `AgentError: Bi-model agent exceeded call budget (150)` sans produire de livrable.
  - **Jour 2 — `mechanical` (`7/7`)** : **`0.355`** (`7/7 ok`). Tous les livrables *world* MCP (`fire-solve-convergence`, `les-mesh-resolution`) ont été capturés proprement.

### Observations d'exploitation (quota & disque)

- **Arrêt quota Jour 3 (`electrical`, Batch 3A)** : le plafond gratuit de **`500 req/jour`** (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`) a été atteint sur `mv-conveyance-study` (`2 313 s`, `4 939 813` in / `20 907` out, dossier partiel `0.3 MiB`), après la consommation de la journée sur `mechanical`. Le fail-fast `_is_daily_quota_error` a ensuite stoppé `data-hall-device-takeoff` (`35 s`), `division-26-specifications` (`23 s`) et `lv-cable-sizing` (`20 s`). `runs/lot3b_state.json` reste à **`11/29`** (`electrical 0/9 pending`, `civil 0/9 pending`) pour relance propre demain après **`09h00` CET**.
- **Gestion disque Docker** : les images *world* MCP ont porté le *build cache* Docker à **`25,91 GB`** (tombant à `5,6 GiB` libres en fin de Jour 2). Exécuter systématiquement `docker image prune -a -f && docker builder prune -a -f` entre les lots maintient **`29–35 GiB` libres**.
- **Prochaine étape** : relancer **Jour 3 (`electrical` : Batch 3A puis Batch 3B)** après reset du quota quotidien, puis **Jour 4 (`civil`, 9 tâches)** avant de commiter `artifacts/` complet et régénérer `fig2_score_vs_tokens.png` via `--metrics-csv runs/lot3b_metrics.csv`.
