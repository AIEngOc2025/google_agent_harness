---
name: ple-mechanical-engineering
description: Guide de modélisation thermo-fluide, de routage MEP 3D/IFC4, d'audit V&V CFD et d'optimisation technico-économique pour les tâches PLE de génie mécanique.
---

# Skill Phase 2 — Génie Mécanique (`ple-mechanical-engineering`)

## 1. Hiérarchie documentaire, multimodalité & anti-distracteurs
- Identifier le document directeur (critère de conception actif, spécification CVC/tuyauterie ex. `23 25 16`, ou standard V&V interne `CFDME_*`) et écarter tout fichier `_CANCELLED`, `_SUPERSEDED`, révision antérieure, station météo hors site ou projet tiers.
- **Inspection multimodale obligatoire** : si un PDF retourne un texte vide, scanné ou des équations aux symboles Unicode doublés/corrompus, convertir les pages en images via `pymupdf` (`page.get_pixmap(dpi=200)`) pour lecture fiable. Sur les tâches d'entreprise, interroger aussi le serveur MCP (`mail`, fichiers) pour ne manquer aucun courriel de cadrage.
- Dans `constraint_register.csv`, ne jamais mentionner un document obsolète dans la colonne `document` (même pour indiquer son rejet ; utiliser les sections de conflit de la note de synthèse pour cela) et couvrir toutes les clauses dures.

## 2. Physique, formules & recettes Python (`scipy`, `numpy`, `ifcopenshell`)
- **Routage MEP 3D sans collision (`solution.py` $\rightarrow$ IFC4)** :
  - Extraire avec précision les coordonnées d'obstacles (poutres, poteaux, trémies, gaines) et de terminaux depuis les planches matricielles `.png` / métadonnées.
  - Concevoir un routeur orthogonal 3D déterministe garantissant : (1) validité du schéma IFC4 (`ifcopenshell`), (2) **zéro collision** avec dégagement strict ($> 2\text{ mm}$ entre solides MEP et structure), (3) **connectivité complète** de tous les terminaux, puis minimisation de la longueur totale de réseau.
  - Attention aux contraintes d'exécution isolée de `solution.py` : n'importer au runtime que les bibliothèques autorisées (`ifcopenshell`, `numpy` et bibliothèque standard), coder en dur les paramètres géométriques extraits (ne pas relire les `.png` au runtime si proscrit), et gérer l'échelle mixte IFC4 (unités projet en `mm` vs placements en `m` selon contrat).
  - **Entités & connectivité MEP (`cable_tray`, `busway`, `chw_pipe`)** : modéliser explicitement chaque segment des 3 services (`IfcCableCarrierSegment` / `IfcPipeSegment` / `IfcFlowSegment` ou `IfcBuildingElementProxy` avec `Name`/`ObjectType`/`Pset_DCM_*` conformes au contrat) avec `IfcExtrudedAreaSolid` non vide, reliés en réseau continu vers chaque rangée de racks ($\ge 80\,\%$) et chaque `CRAH-*` (vérifier `count > 0` par service avant `finish`).
  - **Vérifications géométriques locales obligatoires dans le script de test avant `finish`** :
    1. **Jeu bord-à-bord `cable_tray` / `busway`** : vérifier le jeu net entre faces externes ($\Delta Z - \frac{h_{\text{tray}} + h_{\text{busway}}}{2} \ge 300\text{ mm}$, et non centre-à-centre).
    2. **Bande verticale `Z` libre** : contrôler que `z_bottom` de tout segment reste $\ge 2600\text{ mm}$ (*headroom* et `tray_stack_headroom`) et que `z_top` reste $\le z_{\text{sprinkler}} - 460\text{ mm}$.
    3. **Graphe connexe unique par service** : vérifier sur les boîtes englobantes 3D (tolérance de jonction $\le 250\text{ mm}$, recouvrement des tés/coudes et raccord au point d'entrée de service) que `connected_components == 1` pour chacun des 3 réseaux (`cable_tray`, `busway`, `chw_pipe`).
- **Systèmes fluides, rejet thermique & mise en service (CVC / Process)** :
  - Hydraulique & chasse (*flushing*) : pertes de charge Darcy-Weisbach, intersection courbe pompe / réseau (`scipy.optimize.brentq`), vitesse minimale et nombre de Reynolds de chasse turbulente, bilans de volume/chimie de passivation.
  - Aérothermique & bilans d'eau sur *bins* météo annuels : couplage tour de refroidissement / condenseur / groupe froid, évaporation, purge (*blowdown*), cycles de concentration et indices d'entartrage.
  - Optimisation du coût sur cycle de vie (LCC) : appliquer exactement les facteurs d'actualisation prescrits (ex. FEMP UPV*) sous satisfaction de 100 % des contraintes dures ($h = 1$).
- **Audit V&V CFD & sécurité incendie (`rubric`)** :
  - Ne jamais relancer de solveur CFD si l'énoncé l'interdit ; auditer les journaux existants (résidus, bilans enthalpiques/massiques, pas de temps CFL).
  - Vérifier le critère de résolution de maillage LES ($D^*/\Delta x$ sur l'échelle caractéristique du panache $D^*$, fraction d'énergie cinétique turbulente résolue), les fréquences de pulsation de panache et les critères thermiques d'essai au feu (ASTM E119).

## 3. Conventions d'unités, d'hygiène numérique & de livrables
- **Unités** : respecter scrupuleusement le système prescrit — impérial US en CVC/chantier (`gpm`, `ft`, `°F`, `tons`, `BTUH`, `psig`, `hp`) vs SI strict avec nombre de décimales imposé dans les mémos V&V CFD.
- **Zéro valeur invalide dans les CSV/XLSX** : interdiction absolue de laisser un `NaN`, `Inf`, `TBD` ou chaîne vide dans une colonne numérique (peut annuler toute la note). Vérifier `df.isna().sum().sum() == 0` et `np.isfinite(...)`.
- **Chaînes normatives & cachet P.E.** : inclure les motifs exacts demandés dans les notes `.md`/`.docx` (ex. lignes `GOVERNING CONSTRAINT`, `CONFLICT <n>: ADOPTED ... | SET ASIDE ...`, formulation légale de limite de responsabilité / *stamp boundary language*) sans altérer aucun fichier source existant du workspace.

## 4. Checklist déterministe pré-`finish`
- [ ] Pour `solution.py` : test à froid `python3 output/solution.py /tmp/check.ifc` réussi dans le délai imparti, schéma IFC4 valide, `0` collision et `100 %` connectivité vérifiés par script géométrique.
- [ ] Pour `output/submission.zip` : archive à plat sans dossier parent, tous les CSV/XLSX/JSON exempts de `NaN`/`Inf`/`TBD`, totaux annuels et bilans d'eau/coûts strictement cohérents entre fichiers et plans `.dxf`.
- [ ] `constraint_register.csv` : toutes les familles dures couvertes, `0` document `_SUPERSEDED`/`_CANCELLED` dans la colonne `document`.
- [ ] Pour les mémos `rubric` : aucun fichier d'entrée modifié, unités et arrondis conformes au SOP, et `final_message` synthétique présent.
