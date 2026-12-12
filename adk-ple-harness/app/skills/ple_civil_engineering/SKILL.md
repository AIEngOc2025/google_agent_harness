---
name: ple-civil-engineering
description: Guide de modélisation physique, d'optimisation et d'audit déterministe pour les tâches PLE de génie civil (implantation BIM/IFC4, géotechnique/fondations, hydraulique/VRD, méthodes 4D et revues QA/QC).
---

# Skill Phase 2 — Génie Civil (`ple-civil-engineering`)

## 1. Hiérarchie documentaire & purge des distracteurs
- Établir l'ordre de préséance dès le départ (amendements AHJ / addenda / Basis of Design récent > critères UFC/UFGS actifs > plans généraux).
- Écarter strictement tout fichier marqué `CANCELLED`, `SUPERSEDED`, `prelim`, `draft`, toute période climatique obsolète (ex. AFI ancien face à la normale récente) et tout rapport de parcelle/bloc/phase voisin (`Block B` vs `Block A`, `Phase 1` vs `Phase 3`).
- Ne jamais citer un document abrogé comme référence active dans `constraint_register.xlsx` (pénalité couperet si précision $< 0{,}60$).

## 2. Physique, formules & recettes Python (`scipy`, `shapely`, `ifcopenshell`)
- **Géotechnique & Fondations** :
  - Capacité portante nette (Terzaghi/Meyerhof/Hansen/Vesic) avec correction de nappe phréatique ; proscrire les pressions présomptives si interdites.
  - Tassements élastiques + consolidation 1D (ASTM D2435 : $C_c, C_r, \sigma'_p$) et vérification exacte de la distorsion angulaire $\delta / L$ entre appuis adjacents.
  - Stabilité externe (glissement, renversement/excentricité, soulèvement) et vérifications BA (cisaillement 1D, poinçonnement 2D, acier minimal et flexion ACI 318, classe d'exposition aux sulfates).
  - Colonnes ballastées (*aggregate piers*) : taux de remplacement $a_s$, ratio de concentration de contrainte, tassement composite et coût de mobilisation par foreuse (*rig*).
  - Compactage : vérifier systématiquement la norme exigée (`ASTM D1557` Proctor modifié vs `ASTM D698` standard) sur $\gamma_d / \gamma_{d,\max}$ et la fenêtre hydrique $w - w_{\text{opt}}$.
- **Implantation de site, VRD, Acoustique & IFC4** :
  - Modéliser les empreintes, zones humides (*wetlands* + tampons), reculs et voiries avec `shapely.geometry` (`Polygon`, `LineString`, `.distance()`, `.intersects()`).
  - Acoustique & visibilité 3D : vérifier l'atténuation géométrique ($L_w - 20\log_{10} d - 11\text{ dB}$) et l'interception effective des rayons source–récepteur en $(x, y, z)$ par les bermes/bâtiments.
  - Auto-audit physique obligatoire avant clôture : écrire un script Python indépendant dérivé de l'énoncé (`Task.md`/`agent_view.json`) vérifiant (i) le niveau dB(A) à chaque récepteur sous la limite, (ii) l'interception 3D $(x, y, z)$ de toutes les lignes de vue source–récepteur, (iii) l'autonomie complète de la Phase 1 évaluée isolément, et (iv) les plafonds d'objectif Phase 1 et Total ; enregistrer le bilan dans `.ple_scratch/gate_report.json` (`all_hard_constraints_passed`, `phase1_standalone_passed`, `objective_within_budget`, `failed_constraints: []`).
  - Génération IFC4 : construire des solides extrudés (`IfcExtrudedAreaSolid`) propres, vérifier la tessellation et l'absence de collision route/bâtiment avant clôture.
- **Hydraulique & Ouvrages provisoires (4D)** :
  - Déversoir d'urgence : loi de seuil $Q = C L H^{3/2}$, cote de revanche (*freeboard*), vitesse et dimensionnement du tapis d'enrochement (*riprap apron*).
  - Étaiement / échafaudages / grues : charges par maille, maturité béton avant décoffrage (OSHA 1926.703), amarrages (1926.451) et garde électrique (1926.1408).

## 3. Conventions d'unités & livrables
- **Tâches `checks` / `checks-judge` (`submission.zip` ou `model.ifc`)** :
  - Générer une première version complète du livrable tôt, puis optimiser le coût/objectif $O'$ sous contrainte stricte $G = 1$ (toutes les familles dures satisfaites **et** référencées dans le registre).
  - Respecter les bandes de tolérance entre valeurs déclarées et recalculées (ne jamais surestimer une capacité ni sous-estimer une demande).
  - Archiver les fichiers directement **à la racine** de `output/submission.zip` (aucun sous-dossier parent, $< 25\text{ Mo}$) et respecter le plafond de lignes lues du `constraint_register.xlsx`.
- **Tâches `rubric` (`.docx` + MCP + `final_message: true`)** :
  - Utiliser le template `.docx` fourni (conserver ses sections, en-tête, destinataire, signataire, CC et date exacte).
  - Trancher par une conclusion d'ingénieur explicite (accepté / rejeté / révision requise avec valeurs chiffrées et unités), synchroniser les outils MCP si présents, et résumer la décision dans le message final.

## 4. Checklist déterministe pré-`finish`
- [ ] Livrable présent au chemin exact attendu (`submission/model.ifc`, `output/submission.zip` à plat, ou `.docx` sur `/filesystem/` / `/app/output/`).
- [ ] Script d'auto-vérification Python exécuté avec `0` violation sur 100 % des contraintes dures ($G = 1$), bilan `.ple_scratch/gate_report.json` à jour (`all_hard_constraints_passed=true`, `phase1_standalone_passed=true`, `objective_within_budget=true`, `failed_constraints=[]`) et aucun `NaN`/`None` dans les tableurs/JSON.
- [ ] `constraint_register` (si requis) : 1 clause gouvernante active par ligne, `0` document `CANCELLED`/`SUPERSEDED`/hors-périmètre, toutes les familles dures couvertes sous la limite de lignes.
- [ ] Cohérence croisée vérifiée entre géométrie (`.ifc`/`.dxf`/`.json`), feuilles de calcul (`.xlsx`) et note `design_basis.md` / mémo `.docx`.
