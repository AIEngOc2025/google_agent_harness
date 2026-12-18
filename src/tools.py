# Module des outils d'interaction environnementale, d'extraction et de calcul

import base64
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional, Union

import pandas as pd
import pymupdf

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def list_workspace_files(base_dir: str = ".") -> List[str]:
    """
    @definition : liste récursivement tous les fichiers du répertoire
    @args/params : base_dir (str) chemin du dossier racine à explorer
    @return : List[str] liste des chemins relatifs des fichiers trouvés
    """
    # exploration récursive des chemins
    fichiers = []
    base_path = Path(base_dir)
    for path in base_path.rglob("*"):
        # exclusion des fichiers cachés et environnements virtuels
        if path.is_file() and not any(p.startswith(".") for p in path.parts):
            fichiers.append(str(path.relative_to(base_path)))
    return sorted(fichiers)


def inspect_image(
    file_path: str, max_side_px: int = 1600
) -> Dict[str, Any]:
    """
    @definition : charge et redimensionne une image (.png/.jpg/.webp) en PNG base64 pour vision multimodale
    @args/params : file_path (str) chemin de l'image, max_side_px (int) dimension maximale en pixels
    @return : Dict[str, Any] métadonnées et charge utile base64 (__ple_image__) ou erreur
    """
    # vérification d'existence du fichier image
    path = Path(file_path)
    if not path.exists():
        return {"error": f"Fichier image non trouvé : {file_path}"}

    doc = None
    orig_pix = None
    try:
        orig_pix = pymupdf.Pixmap(str(path))
        orig_w = int(orig_pix.width)
        orig_h = int(orig_pix.height)
        if orig_w <= 0 or orig_h <= 0:
            return {"error": f"Image vide ou illisible : {file_path}"}

        if max(orig_w, orig_h) <= max_side_px:
            if orig_pix.alpha:
                orig_pix = pymupdf.Pixmap(orig_pix, 0)
            png_bytes = orig_pix.tobytes("png")
            out_w, out_h = orig_w, orig_h
        else:
            # Conserver le ratio exact en pixels malgré la conversion interne points/DPI de PyMuPDF
            target_scale = float(max_side_px) / float(max(orig_w, orig_h))
            doc = pymupdf.open(str(path))
            page = doc[0]
            mat = pymupdf.Matrix(
                (orig_w * target_scale) / max(float(page.rect.width), 1.0),
                (orig_h * target_scale) / max(float(page.rect.height), 1.0),
            )
            pix = page.get_pixmap(matrix=mat, alpha=False)
            png_bytes = pix.tobytes("png")
            out_w, out_h = int(pix.width), int(pix.height)

        return {
            "__ple_image__": True,
            "file_path": str(path),
            "file_name": path.name,
            "mime_type": "image/png",
            "orig_width": orig_w,
            "orig_height": orig_h,
            "width": out_w,
            "height": out_h,
            "base64_png": base64.b64encode(png_bytes).decode("ascii"),
        }
    except Exception as exc:
        return {"error": f"Erreur lors du chargement de l'image {file_path} : {exc}"}
    finally:
        if doc is not None:
            doc.close()


def read_workspace_file(
    file_path: str, max_lines: int = 500
) -> Union[str, Dict[str, Any]]:
    """
    @definition : lit et retourne le contenu textuel d'un fichier (ou redirige une image vers inspect_image)
    @args/params : file_path (str) chemin du fichier, max_lines (int) limite
    @return : Union[str, Dict[str, Any]] contenu textuel ou payload multimodal __ple_image__
    """
    # tentative de lecture sécurisée avec redirection multimodale sur les images
    try:
        path = Path(file_path)
        if not path.exists():
            return f"Erreur : Le fichier {file_path} n'existe pas."
        if path.suffix.lower() in IMAGE_EXTENSIONS:
            return inspect_image(str(path))
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = [f.readline() for _ in range(max_lines)]
        return "".join(lines)
    except Exception as exc:
        return f"Erreur lors de la lecture du fichier {file_path} : {exc}"


def write_workspace_file(file_path: str, content: str) -> str:
    """
    @definition : écrit ou met à jour le contenu d'un livrable
    @args/params : file_path (str) destination, content (str) contenu
    @return : str message confirmant l'écriture ou détaillant l'erreur
    """
    # création automatique des dossiers parents si nécessaire
    try:
        path = Path(file_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Succès : Le fichier {file_path} a été écrit avec succès."
    except Exception as exc:
        return f"Erreur lors de l'écriture du fichier {file_path} : {exc}"


def execute_python_code(
    code: str, timeout_seconds: int = 60
) -> Dict[str, Any]:
    """
    @definition : exécute un extrait Python pour des calculs d'ingénierie
    @args/params : code (str) code Python, timeout_seconds (int) durée limite
    @return : Dict[str, Any] statut de succès et flux de sortie
    """
    # exécution via l'interpréteur python du système
    try:
        result = subprocess.run(
            ["python3", "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Délai d'exécution dépassé ({timeout_seconds}s)",
            "returncode": -1,
        }
    except Exception as exc:
        return {
            "success": False,
            "stdout": "",
            "stderr": f"Erreur d'exécution : {exc}",
            "returncode": -1,
        }


def inspect_excel_file(file_path: str) -> Dict[str, Any]:
    """
    @definition : analyse la structure d'un classeur Excel
    @args/params : file_path (str) chemin du fichier Excel à inspecter
    @return : Dict[str, Any] résumé des feuilles et dimensions
    """
    # vérification de l'existence du fichier
    path = Path(file_path)
    if not path.exists():
        return {"error": f"Fichier non trouvé : {file_path}"}

    # inspection des métadonnées du classeur
    try:
        excel_file = pd.ExcelFile(path)
        summary = {"sheet_names": excel_file.sheet_names, "sheets": {}}

        # parcours des feuilles pour extraire les dimensions et colonnes
        for sheet in excel_file.sheet_names:
            df = pd.read_excel(excel_file, sheet_name=sheet, nrows=5)
            summary["sheets"][sheet] = {
                "columns": [str(col) for col in df.columns],
                "sample_rows_count": len(df),
            }
        return summary
    except Exception as exc:
        return {"error": f"Erreur inspection {file_path} : {exc}"}


def read_excel_sheet(
    file_path: str,
    sheet_name: Optional[str] = None,
    max_rows: int = 50,
) -> str:
    """
    @definition : lit une feuille Excel et la formate en tableau markdown
    @args/params : file_path (str) chemin, sheet_name (str) feuille, max (int)
    @return : str contenu formaté en markdown ou message d'erreur
    """
    # chargement des données tabulaires
    try:
        path = Path(file_path)
        if not path.exists():
            return f"Erreur : Le fichier {file_path} n'existe pas."

        # lecture de la feuille spécifiée ou de la première feuille
        target_sheet = sheet_name if sheet_name else 0
        df = pd.read_excel(path, sheet_name=target_sheet, nrows=max_rows)

        # conversion des données en représentation markdown
        preview = df.to_markdown(index=False)
        total_rows = len(df)
        note = f"\n\n*(Affichage des {total_rows} premières lignes)*"
        return preview + note
    except Exception as exc:
        return f"Erreur lecture feuille {sheet_name} dans {file_path} : {exc}"


def inspect_pdf_file(file_path: str) -> Dict[str, Any]:
    """
    @definition : extrait les métadonnées et le nombre de pages d'un PDF
    @args/params : file_path (str) chemin du document PDF
    @return : Dict[str, Any] métadonnées descriptives et volume de pages
    """
    # ouverture du document PDF via PyMuPDF
    path = Path(file_path)
    if not path.exists():
        return {"error": f"Fichier introuvable : {file_path}"}

    try:
        doc = pymupdf.open(path)
        metadata = doc.metadata or {}
        page_count = len(doc)
        toc = doc.get_toc()
        doc.close()

        # structuration du rapport de synthèse
        return {
            "file_name": path.name,
            "total_pages": page_count,
            "title": metadata.get("title", ""),
            "author": metadata.get("author", ""),
            "subject": metadata.get("subject", ""),
            "table_of_contents_entries": len(toc),
        }
    except Exception as exc:
        msg = f"Erreur lors de l'inspection PDF {file_path} : {exc}"
        return {"error": msg}


def read_pdf_pages(
    file_path: str,
    start_page: int = 1,
    end_page: int = 5,
) -> str:
    """
    @definition : extrait le texte d'une plage de pages d'un PDF
    @args/params : file_path (str) chemin, start_page (int), end_page (int)
    @return : str texte extrait par page ou message d'erreur
    """
    # validation de l'existence du fichier
    path = Path(file_path)
    if not path.exists():
        return f"Erreur : Fichier non trouvé : {file_path}"

    try:
        doc = pymupdf.open(path)
        total_pages = len(doc)

        # ajustement des bornes de lecture
        start_idx = max(0, start_page - 1)
        end_idx = min(total_pages, end_page)

        # extraction du texte page par page
        extracted_sections = []
        for pno in range(start_idx, end_idx):
            page_text = doc[pno].get_text("text")
            header = f"--- Page {pno + 1} / {total_pages} ---"
            extracted_sections.append(f"{header}\n{page_text.strip()}")

        doc.close()
        return "\n\n".join(extracted_sections)
    except Exception as exc:
        return f"Erreur lecture pages PDF {file_path} : {exc}"


def search_pdf_text(
    file_path: str,
    query: str,
    max_matches: int = 10,
) -> str:
    """
    @definition : recherche des occurrences textuelles dans un PDF
    @args/params : file_path (str) chemin, query (str) motif, max_matches (int)
    @return : str résumé des occurrences trouvées avec numéros de page
    """
    # vérification du fichier PDF
    path = Path(file_path)
    if not path.exists():
        return f"Erreur : Fichier non trouvé : {file_path}"

    try:
        doc = pymupdf.open(path)
        matches = []

        # balayage de chaque page pour repérer le mot-clé
        for pno, page in enumerate(doc):
            text = page.get_text("text")
            if query.lower() in text.lower():
                # extraction d'un extrait de contexte
                start_pos = max(0, text.lower().find(query.lower()) - 80)
                end_pos = min(len(text), start_pos + 200)
                snippet = text[start_pos:end_pos].replace("\n", " ").strip()
                matches.append(f"Page {pno + 1} : ... {snippet} ...")

            if len(matches) >= max_matches:
                break

        doc.close()

        # mise en forme des résultats
        if not matches:
            return f"Aucune occurrence pour '{query}' dans {file_path}."
        title = f"Occurrences trouvées pour '{query}' ({len(matches)}) :"
        return title + "\n" + "\n".join(matches)
    except Exception as exc:
        return f"Erreur recherche dans {file_path} : {exc}"


def _format_table_markdown(rows: List[List[Any]]) -> str:
    """
    @definition : convertit une matrice de cellules PDF en tableau Markdown propre
    @args/params : rows (List[List[Any]]) lignes brutes extraites d'un tableau PDF
    @return : str représentation Markdown du tableau (chaîne vide si tableau vide)
    """
    # nettoyage des retours à la ligne et valeurs nulles dans chaque cellule
    cleaned: List[List[str]] = []
    for row in rows:
        if not row:
            continue
        cells = [
            str(cell).replace("\n", " ").strip() if cell is not None else ""
            for cell in row
        ]
        if any(cells):
            cleaned.append(cells)

    if not cleaned:
        return ""

    # harmonisation du nombre de colonnes sur l'en-tête
    col_count = max(len(r) for r in cleaned)
    normalized = [r + [""] * (col_count - len(r)) for r in cleaned]
    header = normalized[0]
    sep = ["---"] * col_count
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for body_row in normalized[1:]:
        lines.append("| " + " | ".join(body_row) + " |")
    return "\n".join(lines)


def _page_needs_level2_fallback(text: str, has_visuals: bool) -> Optional[str]:
    """
    @definition : détecte si une page PDF est un scan sans texte ou contient du texte corrompu
    @args/params : text (str) texte natif extrait, has_visuals (bool) présence d'images/dessins
    @return : Optional[str] motif de bascule vers le Niveau 2 ou None si Niveau 1 suffisant
    """
    # cas 1 : page quasi vide contenant des images (scan probable)
    stripped = text.strip()
    if len(stripped) < 30 and has_visuals:
        return "scan_or_empty_text_layer"
    if len(stripped) == 0:
        return "empty_page_text"

    # cas 2 : glyphes non décodés ou encodage CID/Unicode corrompu
    bad_markers = stripped.count("\ufffd") + stripped.count("(cid:")
    if bad_markers >= 3:
        return "corrupted_glyph_encoding"

    return None


def _run_level2_page_fallback(
    pdf_path: Path,
    page_num: int,
    render_dir: Path,
    dpi: int = 200,
) -> Dict[str, Any]:
    """
    @definition : exécute le fallback ciblé Niveau 2 (Docling page_range si dispo + rendu PNG)
    @args/params : pdf_path (Path), page_num (int) 1-indexé, render_dir (Path), dpi (int)
    @return : Dict[str, Any] résultat {'method', 'markdown', 'image_path'} pour la page
    """
    # tentative 2A : conversion ciblée sur une seule page via Docling (si préinstallé hors-ligne)
    docling_md = ""
    method = "pymupdf_png_render"
    try:
        from docling.document_converter import DocumentConverter  # type: ignore

        converter = DocumentConverter()
        conv_res = converter.convert(
            str(pdf_path), page_range=(page_num, page_num)
        )
        docling_md = conv_res.document.export_to_markdown().strip()
        if docling_md:
            method = "docling_targeted_page"
    except Exception:
        # repli silencieux si Docling ou ses poids hors-ligne ne sont pas présents
        docling_md = ""

    # étape 2B : rendu PNG haute définition ciblé pour lecture visuelle / multimodale
    render_dir.mkdir(parents=True, exist_ok=True)
    img_path = render_dir / f"{pdf_path.stem}_page_{page_num}.png"
    doc = pymupdf.open(pdf_path)
    try:
        pix = doc[page_num - 1].get_pixmap(dpi=dpi)
        pix.save(str(img_path))
    finally:
        doc.close()

    return {
        "page": page_num,
        "method": method,
        "markdown": docling_md,
        "image_path": str(img_path),
    }


def extract_pdf_cascade(
    file_path: str,
    start_page: int = 1,
    end_page: int = 5,
    max_fallback_pages: int = 3,
    force_fallback: bool = False,
    render_dir: Optional[str] = None,
) -> Dict[str, Any]:
    """
    @definition : extrait texte et tableaux PDF via une cascade à 2 niveaux (rapide puis ciblé)
    @args/params : file_path, start_page, end_page, max_fallback_pages, force_fallback, render_dir
    @return : Dict[str, Any] texte, tableaux Markdown, pages en fallback Niveau 2 et chemins PNG
    """
    # validation initiale du chemin PDF
    path = Path(file_path)
    if not path.exists():
        return {"error": f"Fichier non trouvé : {file_path}"}

    out_render_dir = (
        Path(render_dir)
        if render_dir
        else (path.parent / ".ple_scratch" / "pdf_renders")
    )

    try:
        doc = pymupdf.open(path)
        total_pages = len(doc)
        start_idx = max(0, start_page - 1)
        end_idx = min(total_pages, max(start_page, end_page))

        # ouverture optionnelle via pdfplumber pour l'extraction vectorielle de tableaux
        plumber_doc = None
        try:
            import pdfplumber  # type: ignore

            plumber_doc = pdfplumber.open(path)
        except Exception:
            plumber_doc = None

        pages_out: List[Dict[str, Any]] = []
        flagged_pages: List[int] = []

        # Niveau 1 : extraction ultra-rapide texte (PyMuPDF) + tables vectorielles (pdfplumber)
        for pno in range(start_idx, end_idx):
            page_num = pno + 1
            fitz_page = doc[pno]
            raw_text = fitz_page.get_text("text").strip()
            has_visuals = bool(fitz_page.get_images()) or bool(
                fitz_page.get_drawings()
            )

            md_tables: List[str] = []
            if plumber_doc is not None and pno < len(plumber_doc.pages):
                for tbl in plumber_doc.pages[pno].extract_tables() or []:
                    formatted = _format_table_markdown(tbl)
                    if formatted:
                        md_tables.append(formatted)
            else:
                # repli vectoriel natif PyMuPDF si pdfplumber est indisponible
                finder = fitz_page.find_tables()
                for tbl in getattr(finder, "tables", []):
                    formatted = _format_table_markdown(tbl.extract())
                    if formatted:
                        md_tables.append(formatted)

            reason = (
                "forced_fallback"
                if force_fallback
                else _page_needs_level2_fallback(raw_text, has_visuals)
            )
            if reason is not None:
                flagged_pages.append(page_num)

            pages_out.append(
                {
                    "page": page_num,
                    "level": 1,
                    "text": raw_text,
                    "tables_markdown": md_tables,
                    "fallback_reason": reason,
                }
            )

        if plumber_doc is not None:
            plumber_doc.close()
        doc.close()

        # Niveau 2 : fallback ciblé limité à max_fallback_pages (1 à 3 pages max)
        fallback_results: List[Dict[str, Any]] = []
        for page_num in flagged_pages[: max(0, max_fallback_pages)]:
            fb = _run_level2_page_fallback(
                pdf_path=path,
                page_num=page_num,
                render_dir=out_render_dir,
            )
            fallback_results.append(fb)
            for item in pages_out:
                if item["page"] == page_num:
                    item["level"] = 2
                    item["fallback_method"] = fb["method"]
                    item["rendered_png"] = fb["image_path"]
                    if fb["markdown"]:
                        item["docling_markdown"] = fb["markdown"]

        # assemblage d'un condensé Markdown directement exploitable par le modèle
        markdown_chunks: List[str] = []
        for item in pages_out:
            hdr = f"--- Page {item['page']}/{total_pages} (Niveau {item['level']}) ---"
            parts = [hdr]
            if item.get("docling_markdown"):
                parts.append(item["docling_markdown"])
            elif item["text"]:
                parts.append(item["text"])
            for idx_t, tbl_md in enumerate(item["tables_markdown"], start=1):
                parts.append(f"[Tableau {idx_t}]\n{tbl_md}")
            if item.get("rendered_png"):
                parts.append(f"[Rendu visuel Niveau 2 : {item['rendered_png']}]")
            markdown_chunks.append("\n\n".join(parts))

        return {
            "file_name": path.name,
            "total_pages": total_pages,
            "pages_processed": [p["page"] for p in pages_out],
            "level2_triggered_pages": [f["page"] for f in fallback_results],
            "fallbacks": fallback_results,
            "markdown": "\n\n".join(markdown_chunks),
        }
    except Exception as exc:
        return {"error": f"Erreur cascade PDF sur {file_path} : {exc}"}
