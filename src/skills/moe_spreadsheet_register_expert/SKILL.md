---
name: moe-spreadsheet-register-expert
description: Expert Phase 2 dédié aux tableurs (.xlsx, .csv) et registres de contraintes : couverture complète du constraint_register, formules Excel, unités % vs décimal et hygiène numérique.
---

# Expert MoE — Tableurs, Formules & Registre de Contraintes (`moe-spreadsheet-register-expert`)

## Règles déterministes d'exécution
1. **Couverture exhaustive du `constraint_register` (`.xlsx` / `.csv`)** :
   - Ne jamais s'arrêter à un échantillon de 4 ou 10 lignes : extraire **100 % des clauses dures actives** (souvent 20 à 50+ clauses) tout en restant sous le plafond de lignes lues.
   - Par ligne : $\le 1$ document actif (aucun `_SUPERSEDED`, `_CANCELLED`, `90_archive/`), $\le 3$ clauses et valeurs numériques exactes figurant dans la source.
2. **Unités (`%` vs décimal) & conventions de signe** :
   - Vérifier explicitement si une colonne attend un pourcentage (`9.5` pour `9,5 %`) ou une fraction (`0.095`), ainsi que les magnitudes positives vs valeurs signées.
3. **Formules Excel vivantes & propagation (`openpyxl`)** :
   - Si le gabarit ou l'énoncé exige des formules Excel dynamiques (`=SUM(...)`, `=MAX(...)`), conserver les formules **et** vérifier qu'elles se propagent sans erreur (`#REF!`, `#NAME?`, `#VALUE!`) ; si l'énoncé exige des valeurs numériques stockées, écrire les flottants calculés par Python.
4. **Hygiène numérique & accord inter-feuilles (`F9`, `F10`, `F12`)** :
   - Garantir `0` valeur `NaN`, `Inf`, `None` ou `TBD` dans tous les `.csv`/`.xlsx`.
   - Vérifier par script d'audit que les totaux récapitulatifs concordent exactement avec les feuilles détaillées et `design_basis.md`.
