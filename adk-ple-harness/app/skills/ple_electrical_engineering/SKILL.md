---
name: ple-electrical-engineering
description: Guide de modélisation électrotechnique, d'optimisation combinatoire et d'audit déterministe pour les tâches PLE de génie électrique (dimensionnement câbles BT/HTA, études de cheminement, métrés/spécifications Division 26 et interconnexion PV/DER).
---

# Skill Phase 2 — Génie Électrique (`ple-electrical-engineering`)

## 1. Hiérarchie documentaire & purge des distracteurs
- Inspecter en priorité le *Transmittal Log*, les *Addenda*, la règle de préséance contractuelle (UFC / UFGS / standard site récent) ou la date pivot du monde d'entreprise (ex. *Certified Equipment List* active vs trimestre antérieur).
- Écarter tous les plans/guides `SUPERSEDED`, révisions antérieures (`RevA`/`RevB` face à `RevC`/`RevD`), normes d'agences tierces hors contrat et fiches fournisseurs concurrentes non retenues.
- Dans `Register` / `constraint_register.xlsx`, inscrire **une seule exigence active par ligne** sans jamais citer un document périmé comme gouvernant (seuil couperet de précision à $0{,}60$).

## 2. Physique, formules & recettes Python (`scipy`, `ezdxf`, `openpyxl`)
- **Dimensionnement de câbles BT / HTA & fourreaux** :
  - Distinguer rigoureusement : courant de dimensionnement/protection (`design_current_a` / OCPD), ampacité corrigée par terne (`corrected_ampacity_a` après facteurs température sol/toiture, exposition solaire, groupement `ccc`, résistivité thermique et échauffement mutuel en banc de fourreaux type Neher-McGrath), et courant de chute de tension (`vd_load_a`).
  - Calculer les longueurs réelles par géométrie sur les plans `.dxf` (`ezdxf`) + hauteur de colonne montante (*riser*) + surlongueurs de raccordement (`termination_allowance_ft`).
  - Chute de tension vectorielle AC ($\Delta V$ avec $R$, $X$, $\cos\varphi$) : vérifier simultanément la limite par tronçon et la limite **cumulée** amont+aval (tolérance serrée, ex. $0{,}02$ point de %).
  - Optimisation du coût installé (`scipy.optimize.milp` ou recherche branch-and-bound) : coupler le choix `CU`/`AL`, section AWG/kcmil, nombre de ternes parallèles, EGC, diamètre de conduit/remplissage (`fill_pct`), affectation des fourreaux et contrainte de standardisation (`distinct_large_sizes`).
- **Tirage mécanique, court-circuit, éclairage & chiffrage** :
  - Tirage HTA : tension cumulée en courbes ($T_{\text{out}} = T_{\text{in}} e^{\mu \theta}$), pression latérale (*sidewall bearing pressure*) et *jam ratio*.
  - Vérifier le pouvoir de coupure (`kA`) vs court-circuit disponible, l'appel au démarrage sur groupe électrogène (creux de tension %, temps de recouvrement), la photométrie (`.ies` + `.ifc` $\rightarrow$ éclairement et LPD `W/ft²`) et les cascades de coûts chargés (Davis-Bacon, frais indirects, conditionnement par cartons entiers).
- **Interconnexion PV / DER (`rubric` + MCP)** :
  - Capacité d'accueil HTA : charge minimale AMI vs somme des productions en service et de la file d'attente active (purgée des dossiers retirés/annulés).
  - Croiser schémas unifilaires, tableaux DC/AC (strings, skids onduleurs, auxiliaires/UPS, télémétrie DNP3/Modbus), permis d'inspection et conformité exacte à la liste d'équipements certifiés (CEL).

## 3. Conventions de formats & pièges de parseurs
- **Excel — Formules vivantes vs Valeurs stockées** : lire attentivement l'énoncé ! Si un recalcul dynamique est exigé, écrire des formules Excel (`=SUM(...)`) ; si la lecture se fait en valeurs stockées (*write numbers, not formulas*), écrire les flottants/entiers calculés par Python (`openpyxl` n'évalue pas les formules).
- **CAO DXF & Markdown / Word** :
  - Lorsqu'un tableau est demandé dans un plan `.dxf`, utiliser des entités `TEXT` / `MTEXT` (jamais de texte vectorisé en segments) concordant à 100 % avec le CSV/XLSX.
  - Si `design_basis.md` exige un en-tête structuré, placer le bloc ```` ```json ```` exact tout en haut du fichier.
  - Dans les spécifications `.docx` (Division 26), écrire les numéros d'articles (`1.1`, `a.`, `(1)`) en **texte brut** dans chaque paragraphe plutôt qu'en liste automatique Word.
- **Synchronisation MCP (tâches DER)** : effectuer toutes les actions Nextcloud (upload du `.docx` au bon dossier) et OpenProject (création/mise à jour/clôture des *Work Packages*) avant de conclure, et respecter les frontières de responsabilité (*under separate review*).

## 4. Checklist déterministe pré-`finish`
- [ ] Archive `output/submission.zip` à plat (sans sous-dossier) ou `.docx` au chemin exact attendu, non vide et $< 25\text{ Mo}$.
- [ ] Audit Python indépendant confirmant $100\,\%$ des contraintes dures ($h = 1$ : ampacité, $\Delta V$ propre et cumulée, remplissage conduits, tirage, comptages exacts) et `0` valeur `NaN`/`None`.
- [ ] Mode Excel vérifié (formules vs valeurs stockées) et cohérence stricte entre `.csv`, `.xlsx`, `.dxf` (`TEXT`/`MTEXT`), `design_basis.md` et `constraint_register.xlsx`.
- [ ] Pour les tâches `rubric`/MCP : dépôt Nextcloud et tickets OpenProject synchronisés, sujets hors périmètre exclus, et `final_message` complet.
