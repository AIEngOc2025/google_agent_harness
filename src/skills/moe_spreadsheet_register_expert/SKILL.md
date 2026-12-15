---
name: moe-spreadsheet-register-expert
description: Expert Phase 2 dédié aux tableurs (.xlsx, .csv) et registres de contraintes : couverture complète du constraint_register, formules Excel, unités % vs décimal et hygiène numérique.
---

# Expert MoE — Tableurs, Formules & Registre de Contraintes (`moe-spreadsheet-register-expert`)

## Règles déterministes d'exécution
1. **Couverture exhaustive du `constraint_register` (`.xlsx` / `.csv`)** :
   - Ne jamais s'arrêter à un échantillon de 4 à 16 lignes : balayer systématiquement **tous** les documents actifs (addenda, transmittals, RFI, géotechnique, *wage determination*, *tree survey*, spécifications) pour atteindre **35 à 45+ clauses dures actives** (tout en restant sous le plafond de lignes lues).
   - Par ligne : $\le 1$ document actif (aucun `_SUPERSEDED`, `_CANCELLED`, `90_archive/`), $\le 3$ clauses et valeurs numériques exactes figurant dans la source.
2. **Unités (`%` vs décimal) & conventions de signe** :
   - Vérifier explicitement si une colonne attend un pourcentage (`9.5` ou `12.87` pour `9,5 %` / `12,87 %`) ou une fraction (`0.095`), ainsi que les magnitudes positives vs valeurs signées.
3. **Formules Excel vivantes & propagation réelle (`S10_formulas_live`)** :
   - **N'éditer que les cellules d'entrée / quantités** dans les templates `.xlsx` : ne jamais écraser les formules des onglets `Rollup` / `Summary` / `Cost` par des valeurs en dur si des formules dynamiques sont attendues.
   - Vérifier en Python que le graphe de formules reste intact (`#REF!`, `#NAME?`, `#VALUE!`, `#DIV/0!` interdits) et que toute modification d'une cellule d'entrée se propage jusqu'aux totaux (`S06`, `S07`, `cost_usd`). Si `libreoffice`/`soffice` est disponible (`soffice --headless --convert-to xlsx`), recalculer et inspecter les valeurs mises en cache.
4. **Hygiène numérique & accord inter-feuilles (`F9`, `F10`, `F12`)** :
   - Garantir `0` valeur `NaN`, `Inf`, `None` ou `TBD` dans tous les `.csv`/`.xlsx`.
   - Vérifier par script d'audit que les totaux récapitulatifs concordent exactement avec les feuilles détaillées et `design_basis.md`.
