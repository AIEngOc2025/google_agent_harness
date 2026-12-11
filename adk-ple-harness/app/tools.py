"""Outils ADK branchés sur taskbridge.Session pour le harnais PLE."""

from __future__ import annotations

import contextvars
import shlex
from typing import Any

# Variable de contexte stockant la session taskbridge active pour la tâche en cours
CURRENT_SESSION: contextvars.ContextVar[Any] = contextvars.ContextVar(
    "ple_taskbridge_session", default=None
)

MAX_OUTPUT_CHARS = 12000


def set_session(session: Any) -> contextvars.Token[Any]:
    """
    @definition : enregistre la session taskbridge active dans le contexte asynchrone
    @args/params : session (Any) instance de taskbridge.Session ou équivalent
    @return : contextvars.Token permettant de restaurer le contexte précédent
    """
    # mémorisation de la session pour les appels d'outils de cette tâche
    return CURRENT_SESSION.set(session)


def get_session() -> Any:
    """
    @definition : récupère la session taskbridge active depuis le contexte
    @args/params : aucun
    @return : Any session active ou None si absente
    """
    return CURRENT_SESSION.get()


def _truncate_text(text: str, limit: int = MAX_OUTPUT_CHARS) -> tuple[str, bool]:
    """
    @definition : tronque une chaîne de caractères à une taille maximale définie
    @args/params : text (str) texte source, limit (int) nombre maximal de caractères
    @return : tuple[str, bool] texte éventuellement tronqué et indicateur de troncature
    """
    if len(text) <= limit:
        return text, False
    # ajout d'un marqueur explicite lorsque la sortie dépasse la limite
    return text[:limit] + "\n...[sortie tronquée]", True


async def list_workspace_files(max_depth: int = 4) -> dict[str, Any]:
    """
    @definition : liste les fichiers visibles de l'espace de travail du conteneur
    @args/params : max_depth (int) profondeur maximale de parcours (1 à 10)
    @return : dict dictionnaire contenant status, files et count ou un message d'erreur
    """
    session = get_session()
    if session is None:
        return {"status": "error", "message": "Aucune session taskbridge active."}

    # bornage de la profondeur pour éviter une exploration excessive
    depth = max(1, min(int(max_depth), 10))
    cmd = (
        f"find . -maxdepth {depth} -type f -not -path '*/.*' "
        "| sort | head -500"
    )
    try:
        res = await session.exec(cmd, timeout_sec=30)
    except Exception as exc:
        return {"status": "error", "message": f"Échec du listage : {exc}"}

    if res.get("timed_out"):
        return {"status": "error", "message": "Délai dépassé lors du listage."}

    exit_code = int(res.get("exit_code", 0))
    output = str(res.get("output") or "")
    if exit_code != 0:
        return {
            "status": "error",
            "exit_code": exit_code,
            "message": output or "La commande find a échoué.",
        }

    files = [line.strip() for line in output.splitlines() if line.strip()]
    return {
        "status": "success",
        "count": len(files),
        "files": files,
        "truncated": bool(res.get("truncated", False)) or len(files) >= 500,
    }


async def read_workspace_file(
    path: str,
    start_line: int = 1,
    end_line: int = 400,
) -> dict[str, Any]:
    """
    @definition : lit une plage de lignes d'un fichier texte dans le conteneur
    @args/params : path (str) chemin du fichier, start_line (int) ligne de début, end_line (int) ligne de fin
    @return : dict dictionnaire avec le contenu extrait ou une erreur structurée
    """
    session = get_session()
    if session is None:
        return {"status": "error", "message": "Aucune session taskbridge active."}

    if not isinstance(path, str) or not path.strip():
        return {"status": "error", "message": "Le chemin du fichier est vide."}

    start = max(1, int(start_line))
    end = int(end_line)
    if end < start:
        return {
            "status": "error",
            "message": f"Plage invalide : end_line ({end}) < start_line ({start}).",
        }

    try:
        raw_bytes = await session.read_file(path)
    except Exception as exc:
        return {"status": "error", "message": f"Impossible de lire {path} : {exc}"}

    # détection des fichiers binaires (PDF, Excel, IFC, images, etc.)
    if b"\x00" in raw_bytes:
        return {
            "status": "error",
            "message": (
                f"Le fichier '{path}' est binaire. "
                "Utilisez execute_command avec un script Python pour l'inspecter."
            ),
        }

    text = raw_bytes.decode("utf-8", errors="replace")
    lines = text.splitlines()
    selected = "\n".join(lines[start - 1 : end])
    clipped, truncated = _truncate_text(selected, MAX_OUTPUT_CHARS)
    return {
        "status": "success",
        "path": path,
        "start_line": start,
        "end_line": min(end, len(lines)),
        "total_lines": len(lines),
        "truncated": truncated or len(lines) > end,
        "content": clipped,
    }


async def write_workspace_file(path: str, content: str) -> dict[str, Any]:
    """
    @definition : écrit ou remplace un fichier texte dans l'espace de travail du conteneur
    @args/params : path (str) chemin cible, content (str) contenu UTF-8 à écrire
    @return : dict dictionnaire indiquant le statut et la taille écrite en octets
    """
    session = get_session()
    if session is None:
        return {"status": "error", "message": "Aucune session taskbridge active."}

    if not isinstance(path, str) or not path.strip():
        return {"status": "error", "message": "Le chemin cible est vide."}

    # création préalable du dossier parent si le chemin est imbriqué
    parent_dir = path.rsplit("/", 1)[0] if "/" in path else ""
    if parent_dir:
        try:
            mkdir_res = await session.exec(
                f"mkdir -p {shlex.quote(parent_dir)}", timeout_sec=15
            )
            if int(mkdir_res.get("exit_code", 0)) != 0:
                return {
                    "status": "error",
                    "message": f"Impossible de créer le dossier {parent_dir}.",
                }
        except Exception as exc:
            return {
                "status": "error",
                "message": f"Erreur lors de la création du dossier {parent_dir} : {exc}",
            }

    try:
        written_bytes = await session.write_file(path, content)
    except Exception as exc:
        return {"status": "error", "message": f"Échec d'écriture sur {path} : {exc}"}

    return {
        "status": "success",
        "path": path,
        "bytes_written": written_bytes,
    }


async def execute_command(command: str, timeout_sec: int = 120) -> dict[str, Any]:
    """
    @definition : exécute une commande bash ou un script Python dans le conteneur de tâche
    @args/params : command (str) commande shell à lancer, timeout_sec (int) délai maximal en secondes
    @return : dict dictionnaire contenant status, exit_code, output et timed_out
    """
    session = get_session()
    if session is None:
        return {"status": "error", "message": "Aucune session taskbridge active."}

    if not isinstance(command, str) or not command.strip():
        return {"status": "error", "message": "La commande est vide."}

    # bornage du délai selon la limite du protocole taskbridge (600 s max)
    bounded_timeout = max(1, min(int(timeout_sec), 600))
    try:
        res = await session.exec(command, timeout_sec=bounded_timeout)
    except Exception as exc:
        return {"status": "error", "message": f"Erreur d'exécution : {exc}"}

    exit_code = int(res.get("exit_code", 0))
    timed_out = bool(res.get("timed_out", False))
    raw_output = str(res.get("output") or "")
    clipped_output, clipped = _truncate_text(raw_output, MAX_OUTPUT_CHARS)
    truncated = bool(res.get("truncated", False)) or clipped

    if timed_out or exit_code != 0:
        return {
            "status": "error",
            "exit_code": exit_code,
            "timed_out": timed_out,
            "truncated": truncated,
            "output": clipped_output,
        }

    return {
        "status": "success",
        "exit_code": exit_code,
        "timed_out": False,
        "truncated": truncated,
        "output": clipped_output,
    }


def _format_table_markdown(rows: list[list[Any]]) -> str:
    """
    @definition : convertit une matrice de cellules PDF en tableau Markdown propre
    @args/params : rows (list[list[Any]]) lignes brutes extraites d'un tableau PDF
    @return : str représentation Markdown du tableau (chaîne vide si vide)
    """
    cleaned: list[list[str]] = []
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


def _page_needs_level2_fallback(text: str, has_visuals: bool) -> str | None:
    """
    @definition : détecte si une page PDF est un scan sans texte ou contient du texte corrompu
    @args/params : text (str), has_visuals (bool)
    @return : str | None motif de bascule vers le Niveau 2 ou None
    """
    stripped = text.strip()
    if len(stripped) < 30 and has_visuals:
        return "scan_or_empty_text_layer"
    if len(stripped) == 0:
        return "empty_page_text"
    if stripped.count("\ufffd") + stripped.count("(cid:") >= 3:
        return "corrupted_glyph_encoding"
    return None


def _run_level2_page_fallback(
    pdf_path: Path,
    page_num: int,
    render_dir: Path,
    dpi: int = 200,
) -> dict[str, Any]:
    """
    @definition : exécute le fallback ciblé Niveau 2 (Docling page_range si dispo + rendu PNG)
    @args/params : pdf_path (Path), page_num (int), render_dir (Path), dpi (int)
    @return : dict[str, Any] résultat {'page', 'method', 'markdown', 'image_path'}
    """
    import pymupdf
    from pathlib import Path

    docling_md = ""
    method = "pymupdf_png_render"
    try:
        from docling.document_converter import DocumentConverter  # type: ignore

        converter = DocumentConverter()
        conv_res = converter.convert(str(pdf_path), page_range=(page_num, page_num))
        docling_md = conv_res.document.export_to_markdown().strip()
        if docling_md:
            method = "docling_targeted_page"
    except Exception:
        docling_md = ""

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
    render_dir: str | None = None,
) -> dict[str, Any]:
    """
    @definition : extrait texte et tableaux PDF via une cascade à 2 niveaux (rapide puis ciblé)
    @args/params : file_path, start_page, end_page, max_fallback_pages, force_fallback, render_dir
    @return : dict[str, Any] texte, tableaux Markdown, pages en fallback Niveau 2 et chemins PNG
    """
    import pymupdf
    from pathlib import Path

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

        plumber_doc = None
        try:
            import pdfplumber  # type: ignore

            plumber_doc = pdfplumber.open(path)
        except Exception:
            plumber_doc = None

        pages_out: list[dict[str, Any]] = []
        flagged_pages: list[int] = []

        # Niveau 1 : extraction rapide texte (PyMuPDF) + tables vectorielles (pdfplumber)
        for pno in range(start_idx, end_idx):
            page_num = pno + 1
            fitz_page = doc[pno]
            raw_text = fitz_page.get_text("text").strip()
            has_visuals = bool(fitz_page.get_images()) or bool(
                fitz_page.get_drawings()
            )

            md_tables: list[str] = []
            if plumber_doc is not None and pno < len(plumber_doc.pages):
                for tbl in plumber_doc.pages[pno].extract_tables() or []:
                    formatted = _format_table_markdown(tbl)
                    if formatted:
                        md_tables.append(formatted)
            else:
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
        fallback_results: list[dict[str, Any]] = []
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

        markdown_chunks: list[str] = []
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


# Groupes d'outils exposés aux différentes variantes d'agents
READ_ONLY_TOOLS = [list_workspace_files, read_workspace_file]
EXPLORER_TOOLS = READ_ONLY_TOOLS + [extract_pdf_cascade, execute_command]
ALL_TOOLS = READ_ONLY_TOOLS + [
    extract_pdf_cascade,
    write_workspace_file,
    execute_command,
]
