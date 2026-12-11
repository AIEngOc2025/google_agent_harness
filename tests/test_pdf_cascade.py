"""Tests unitaires de la cascade d'extraction PDF à 2 niveaux (src/tools.py)."""

import asyncio
import json
from pathlib import Path

import pymupdf

from eval.synthetic import SyntheticSession
from harness import run_tool
from src.tools import extract_pdf_cascade


def _build_vector_table_pdf(dest: Path) -> None:
    """
    @definition : génère un PDF vectoriel contenant du texte et un tableau à 2 lignes
    @args/params : dest (Path) chemin du fichier PDF à créer
    @return : None
    """
    # création d'une page vectorielle avec grille explicite détectable par pdfplumber
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(
        (50, 50),
        "Specification table for low-voltage feeders and ampacity limits.",
        fontsize=12,
    )

    # tracé d'une grille 3x2 (x: 50, 200, 350 ; y: 100, 130, 160, 190)
    xs = [50, 200, 350]
    ys = [100, 130, 160, 190]
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y))

    rows = [
        ("Circuit", "Ampacity_A"),
        ("F-101", "225"),
        ("F-102", "400"),
    ]
    for r_idx, (c1, c2) in enumerate(rows):
        y_text = ys[r_idx] + 20
        page.insert_text((60, y_text), c1, fontsize=11)
        page.insert_text((210, y_text), c2, fontsize=11)

    doc.save(str(dest))
    doc.close()


def _build_scanned_page_pdf(dest: Path) -> None:
    """
    @definition : génère un PDF de 2 pages (page 1 image raster sans texte, page 2 texte natif)
    @args/params : dest (Path) chemin du fichier PDF à créer
    @return : None
    """
    # page 1 : insertion d'un pixmap simulant un scan sans couche texte
    doc = pymupdf.open()
    p1 = doc.new_page(width=400, height=400)
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 80, 80), 0)
    pix.clear_with(200)
    p1.insert_image(pymupdf.Rect(40, 40, 240, 240), pixmap=pix)

    # page 2 : texte vectoriel normal (> 30 caractères)
    p2 = doc.new_page(width=400, height=400)
    p2.insert_text(
        (40, 80),
        "Normal vector text page with clear engineering parameters: P = 150 kW.",
        fontsize=11,
    )
    doc.save(str(dest))
    doc.close()


def test_level1_fast_path_extracts_vector_table_without_fallback(
    tmp_path: Path,
) -> None:
    """
    @definition : vérifie que le Niveau 1 extrait texte + tableau Markdown sans Niveau 2
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    # test du chemin rapide PyMuPDF + pdfplumber
    pdf_file = tmp_path / "spec_table.pdf"
    _build_vector_table_pdf(pdf_file)

    res = extract_pdf_cascade(str(pdf_file), start_page=1, end_page=1)
    assert "error" not in res
    assert res["level2_triggered_pages"] == []
    assert "F-101" in res["markdown"]
    assert "| Circuit | Ampacity_A |" in res["markdown"]
    assert "| F-102 | 400 |" in res["markdown"]


def test_level2_fallback_triggers_only_on_scanned_pages(tmp_path: Path) -> None:
    """
    @definition : vérifie que seule la page scannée déclenche le Niveau 2 (rendu PNG ciblé)
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    # création du PDF mixte (page 1 scannée, page 2 vectorielle)
    pdf_file = tmp_path / "mixed_scan.pdf"
    _build_scanned_page_pdf(pdf_file)

    res = extract_pdf_cascade(
        str(pdf_file),
        start_page=1,
        end_page=2,
        max_fallback_pages=2,
        render_dir=str(tmp_path / "renders"),
    )
    assert "error" not in res
    assert res["pages_processed"] == [1, 2]
    assert res["level2_triggered_pages"] == [1]
    assert len(res["fallbacks"]) == 1

    png_path = Path(res["fallbacks"][0]["image_path"])
    assert png_path.is_file()
    assert png_path.stat().st_size > 0
    assert "Page 1/2 (Niveau 2)" in res["markdown"]
    assert "Page 2/2 (Niveau 1)" in res["markdown"]


def test_harness_dispatches_extract_pdf_cascade(tmp_path: Path) -> None:
    """
    @definition : vérifie que run_tool route correctement extract_pdf_cascade dans le workspace
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    # exécution via le routeur d'outils du harnais
    pdf_file = tmp_path / "doc.pdf"
    _build_vector_table_pdf(pdf_file)
    session = SyntheticSession(tmp_path, "Read PDF table")

    raw_out = asyncio.run(
        run_tool(
            session,
            "extract_pdf_cascade",
            json.dumps({"file_path": "doc.pdf", "start_page": 1, "end_page": 1}),
            work_dir=tmp_path,
        )
    )
    parsed = json.loads(raw_out)
    assert parsed["file_name"] == "doc.pdf"
    assert parsed["level2_triggered_pages"] == []
    assert "Ampacity_A" in parsed["markdown"]
