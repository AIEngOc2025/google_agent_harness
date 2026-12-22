---
name: ple-structural-engineering
description: Guide de mécanique des structures, de réconciliation géométrique 3D as-built, d'optimisation sous contraintes dures et de production CAO/tableurs pour les tâches PLE d'ingénierie des structures.
---

# Skill Phase 2 — Ingénierie des Structures (`ple-structural-engineering`)

## 1. Réconciliation géométrique *as-built* & hiérarchie documentaire
- **Ne jamais se fier aux seuls plans 2D initiaux** : lire **tous les fichiers actifs** de `project/` (`00_admin`, `10_drawings`, `20_survey`, `30_structural`, `40_wind`, `70_procurement`) par script Python (`pymupdf`, `python-docx`, `openpyxl`, `ezdxf`) en réconciliant la géométrie réelle à partir du modèle `.ifc`, du nuage de points `.ply`, des RFI approuvées, des bordereaux de fabrication et des plans de détail récents (contours non rectangulaires, trémies de toiture, ouvertures de quais, position réelle des RTU et écrans).
- **Toujours copier `templates/*.xlsx` et `templates/*.dxf`** comme point de départ (ne jamais repartir d'un classeur ou DXF vierge), et charger strictement les codes produits/jauges autorisés depuis `project/70_procurement/` (ne jamais inventer un code hors catalogue).
- Purger impérativement les distracteurs : archives `90_archive/`, documents `SUPERSEDED` / `CANCELLED`, notes préliminaires antérieures et études portant sur d'autres bâtiments ou lots (`Hall A` vs `Hall C`, autre parcelle).
- **Règles strictes du `constraint_register.xlsx`** :
  - Respecter le plafond de lignes lues (ex. $150$ ou $400$ lignes) et le seuil couperet de précision ($0{,}60$).
  - Par ligne : $\le 1$ document actif, $\le 3$ clauses et $\le 8$ valeurs numériques figurant textuellement dans la source citée ; `0` référence à une archive obsolète.
  - Toute famille de contraintes *HARD* doit être à la fois **satisfaite physiquement** et **enregistrée** avec sa clause gouvernante pour débloquer le score d'optimisation ($0{,}6\,\mathbb{I}[h=1]\,O'$).

## 2. Physique, formules & recettes Python (`numpy`, `scipy`, `ezdxf`)
- **Diaphragmes de toiture en bac acier & contreventement latéral (Vent / Séisme)** :
  - Calculer la raideur de cisaillement effective $G'$ du bac acier (ex. profil `B-36` selon SDI : jauge, schéma de fixation sur appuis `36/n` et coutures longitudinales *sidelaps*) par zone.
  - Assembler le modèle mécanique couplé prescrit par les critères EOR : bandes de cisaillement du diaphragme en série avec les raideurs latérales des éléments verticaux (voiles préfabriqués en béton ou palées triangulées).
  - Vérifier systématiquement **l'équilibre global des forces** ($\sum \text{réactions} = \text{charge totale appliquée}$ à $< 0{,}5\,\%$) et caler d'abord le script Python sur l'exemple de vérification fourni dans les documents du projet lorsqu'il existe.
  - Extraire : flux de cisaillement par zone/ligne, efforts de membrures (*chords*), efforts de collecteurs/tirants (avec facteur de surrésistance sismique $\Omega_0$ selon ASCE 7), flèche maximale en plan et classification du diaphragme (flexible / semi-rigide / rigide).
- **Charges gravitaires, congères de neige & arrachement au vent (Roof Deck)** :
  - Combiner poids propre, surcharge de toiture, congères de neige triangulaires (*snow drifts* ASCE 7 contre acrotères et équipements RTU), poids sismique effectif (incluant RTU et porte-à-faux d'acrotères) et pressions d'arrachement au vent C&C par zones (`1`, `2`, `3`).
  - Appliquer exactement la règle de discrétisation géométrique de l'énoncé (ex. suppression intégrale des mailles touchant une trémie) et optimiser le zonage de jauge/fixations pour minimiser le coût installé tout en maintenant tous les ratios Demande/Capacité $\le 1{,}0$.
- **Revue EOR & gestion de configuration contractuelle** :
  - Extraire à la fois le texte et les **annotations graphiques PDF** (`page.annots()` via `pymupdf`), propager transitivement les impacts inter-disciplines et optimiser le planning/coût d'émission sous règles contractuelles (USACE/NAVFAC/FAR).
- **Résilience hors-ligne** : en environnement `no-network`, prévoir un parseur léger en Python standard / `numpy` pour les fichiers texte `.ifc` (entités STEP) ou `.ply` (ASCII/binaire) si une bibliothèque spécialisée n'est pas préinstallée.

## 3. Conventions de signes, CAO DXF & rédaction
- **Conventions numériques** : vérifier si les colonnes attendent des **magnitudes positives** ou des valeurs signées, et respecter exactement les noms d'onglets, clés JSON, colonnes et unités (`ft`, `kip`, `plf`, `psf`, `in`) des fichiers de `templates/` (sans suffixe `_TEMPLATE` dans le livrable final).
- **Plans `.dxf` (`ezdxf`)** : travailler en pieds sur l'origine de la grille bâtiment, créer exactement les calques imposés, fermer toutes les polylignes de zones (`LWPOLYLINE` fermées) et placer les étiquettes `TEXT` à l'intérieur de chaque polygone.
- **Note `design_basis.md` & `calculations.pdf`** : générer un vrai `calculations.pdf` multi-sections (`>= 2 Ko`, via `pymupdf` ou `matplotlib.backends.backend_pdf`) et un `design_basis.md` complet (`>= 1,5 Ko`) incluant tous les tableaux et le bloc JSON requis — **jamais** de fichier *placeholder* ; justifier la résolution des conflits documentaires, et **ne jamais copier verbatim une séquence $\ge 16$ mots** issue d'une norme fournie (paraphraser systématiquement).

## 4. Checklist déterministe pré-`finish`
- [ ] `output/submission.zip` généré tôt puis mis à jour, $< 25\text{ Mo}$, contenant tous les fichiers **à plat à la racine** (aucun dossier englobant, aucun suffixe `_TEMPLATE`). **Jamais de valeurs *placeholder*/`TBD`/estimées** : toutes les valeurs de `lateral_schedule.xlsx` et `constraint_register.xlsx` doivent provenir de l'extraction Python effective des fichiers actifs de `project/`.
- [ ] Équilibre statique global vérifié ($< 0{,}5\,\%$), tous les ratios Demande/Capacité $\le 1{,}0$, conventions de signe/magnitude respectées, aucun `NaN`/`None` dans les `.xlsx`/`.csv`/`.json`.
- [ ] `constraint_register.xlsx` audité : nombre de lignes $\le$ plafond, `0` source `90_archive/`/`SUPERSEDED`/hors-bâtiment, $\le 1$ document et $\le 3$ clauses par ligne, 100 % des familles *HARD* enregistrées.
- [ ] Fichier `.dxf` relu sans erreur par `ezdxf.readfile()` (calques, `LWPOLYLINE` fermées, `TEXT` internes) et `design_basis.md` vérifié (bloc JSON présent, aucune copie verbatim $\ge 16$ mots).
