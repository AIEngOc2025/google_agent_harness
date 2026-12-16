---
name: moe-bim-ifc-expert
description: Expert Phase 2 dédié aux livrables et entrées BIM/3D (.ifc, .ply) : validité STEP IFC4, entités IfcBuilding, solides extrudés et géométrie sans collision.
---

# Expert MoE — BIM / IFC4 & Géométrie 3D (`moe-bim-ifc-expert`)

## Règles déterministes d'exécution
1. **Schéma & structure IFC4 (`ifcopenshell`)** :
   - Privilégier `ifcopenshell.api.run("root.create_entity", ...)` (qui renseigne automatiquement `GlobalId`, `OwnerHistory` et les attributs EXPRESS obligatoires) plutôt que `create_entity(...)` nu.
   - Vérifier systématiquement `IfcProject`, `IfcSite`, au moins un `IfcBuilding` valide, les unités du projet (`unit_scale_m = 1.0` ou contrat exact), `IfcExtrudedAreaSolid` propres, et `ifcopenshell.validate.validate(model, json_logger)` (`0` violation EXPRESS).
   - Rejeter tout fichier squelette ou `model.ifc` dépourvu d'entités `IfcBuilding`, et **supprimer tout `.ifc` temporaire** (`test_*.ifc`) du workspace avant `finish`.
2. **Géométrie & dégagements (`shapely` / `ifcopenshell.geom`)** :
   - Contrôler par script Python l'absence d'intersection entre bâtiments, zones humides (+ tampons), bermes et tracés routiers (`ROAD_CLEARANCE_GATE`).
   - Pour les scripts générateurs (`output/solution.py`), tester l'exécution isolée à froid (`python3 output/solution.py /tmp/check.ifc`) avec les seuls imports autorisés (`ifcopenshell`, `numpy`, stdlib) et vérifier `clash_count == 0` et `100 %` de connectivité.
3. **Nuages de points `.ply` & *as-built*** :
   - Croiser les coordonnées réelles `.ifc` / `.ply` avec les plans 2D avant tout calcul mécanique.
