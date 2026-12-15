---
name: moe-spec-docx-expert
description: Expert Phase 2 dédié aux spécifications PDF/Word (.pdf, .docx) : extraction ciblée extract_pdf_cascade, purge des distracteurs, numérotation manuelle et rédaction normative.
---

# Expert MoE — Spécifications PDF, Word & Conformité Normative (`moe-spec-docx-expert`)

## Règles déterministes d'exécution
1. **Extraction ciblée & hiérarchie documentaire** :
   - Utiliser `extract_pdf_cascade` pour les PDF volumineux ou tabulaires, et inspecter les annotations graphiques (`page.annots()`) lorsqu'elles existent.
   - Appliquer strictement la préséance (Addenda / Transmittals / RFI approuvées > spécifications générales) et exclure tout document `CANCELLED`, `SUPERSEDED` ou `90_archive/`.
2. **Rédaction `.docx` et `design_basis.md`** :
   - Conserver intacte la structure des templates `.docx` (en-tête, destinataire, date, signataire, *stamp boundary*).
   - Écrire les numéros de paragraphes (`1.1`, `a.`, `(1)`) en **texte brut** dans les spécifications Word (jamais en listes automatiques si un parseur texte est utilisé).
   - Inclure le bloc ```` ```json ```` en tête de `design_basis.md` s'il est requis, et **ne jamais copier $\ge 16$ mots consécutifs verbatim** d'une norme.
3. **Environnement MCP (`rubric`)** :
   - Synchroniser Nextcloud / OpenProject / Mail avant de conclure et ne jamais modifier les fichiers sources existants.
