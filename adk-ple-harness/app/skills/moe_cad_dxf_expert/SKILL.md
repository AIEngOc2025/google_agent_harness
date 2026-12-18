---
name: moe-cad-dxf-expert
description: Expert Phase 2 dédié aux plans CAO et planches matricielles (.dxf, .png) : lecture ezdxf, accord géométrique plans/tableurs et génération DXF conforme.
---

# Expert MoE — CAO / Plans DXF & Planches 2D (`moe-cad-dxf-expert`)

## Règles déterministes d'exécution
1. **Extraction fiable des géométries d'entrée** :
   - Lire les plans `.dxf` avec `ezdxf` (calques, `LWPOLYLINE`, `LINE`, `INSERT`, `TEXT`/`MTEXT`).
   - **Inspection visuelle obligatoire des `.png`** : appeler `inspect_image` sur chaque planche clé (`A-101` plan masse/rangées, `A-301` coupes verticales `Z`/plénum/sprinklers, `E-101`, `M-101`, `F-101`) afin d'extraire les dimensions réelles, le nombre exact de rangées (`A..F`), les cotes verticales `Z`, les obstacles et les points d'entrée de service au lieu d'inventer des valeurs.
   - Ne jamais supposer une empreinte rectangulaire simple si le `.dxf` / `.ifc` / `.png` montre des décrochements, trémies ou ouvertures.
2. **Génération `.dxf` conforme (`ezdxf`)** :
   - Respecter l'origine, les unités (`ft` ou `m`) et les noms exacts de calques prescrits par les gabarits.
   - Utiliser des `LWPOLYLINE` **fermées** pour les zones et des entités `TEXT` / `MTEXT` (jamais de texte vectorisé en segments) placées à l'intérieur des polygones.
3. **Accord strict Plans ↔ Tableurs ↔ PDF (`G1`, `G13`, `G14`)** :
   - Vérifier par script Python que chaque étiquette, longueur, débit/charge ou référence de zone présente dans le `.dxf` concorde à 100 % avec le `.xlsx`/`.csv` et le schéma du `.pdf`.
   - Relire le `.dxf` généré via `ezdxf.readfile()` avant `finish`.
