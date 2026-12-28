"""Generate the three required Stage 1 PLE writeup figures (300 DPI PNGs).

Produces:
- graphics/fig1_architecture.png
- graphics/fig2_score_vs_tokens.png
- graphics/fig3_dev_failures.png

All plotted metrics come strictly from measured dev-set evaluations recorded
in notes/Rapport_technique_2026-11-17.md. An optional --metrics-csv argument
allows regenerating fig2_score_vs_tokens.png from full 29-task eval/run.py
exports once available.
"""

import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


# Palette harmonisée et accessible (daltonisme)
COLOR_BLUE = "#1D4ED8"
COLOR_BLUE_LIGHT = "#DBEAFE"
COLOR_TEAL = "#0F766E"
COLOR_TEAL_LIGHT = "#CCFBF1"
COLOR_AMBER = "#B45309"
COLOR_AMBER_LIGHT = "#FEF3C7"
COLOR_SLATE = "#334155"
COLOR_SLATE_LIGHT = "#F1F5F9"
COLOR_RED = "#B91C1C"
COLOR_RED_LIGHT = "#FEE2E2"
COLOR_PURPLE = "#6D28D9"
COLOR_PURPLE_LIGHT = "#EDE9FE"
COLOR_BORDER = "#94A3B8"


def _draw_box(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    subtitle: str,
    facecolor: str,
    edgecolor: str,
    title_size: float = 9.5,
    sub_size: float = 7.4,
    lw: float = 1.4,
) -> None:
    """
    @definition : Dessine une boîte arrondie avec titre et sous-titre sur un axe matplotlib.
    @args/params : ax (Axes), x/y/w/h (géométrie en coordonnées axes), title/subtitle (textes), facecolor/edgecolor (couleurs), tailles et épaisseur.
    @return : None
    """
    # Création du rectangle arrondi principal
    patch = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.018",
        facecolor=facecolor,
        edgecolor=edgecolor,
        linewidth=lw,
        zorder=2,
    )
    ax.add_patch(patch)

    # Placement du titre et du sous-titre centrés
    if subtitle:
        ax.text(
            x + w / 2.0,
            y + h * 0.67,
            title,
            ha="center",
            va="center",
            fontsize=title_size,
            fontweight="bold",
            color="#0F172A",
            zorder=3,
        )
        ax.text(
            x + w / 2.0,
            y + h * 0.30,
            subtitle,
            ha="center",
            va="center",
            fontsize=sub_size,
            color="#334155",
            linespacing=1.28,
            zorder=3,
        )
    else:
        ax.text(
            x + w / 2.0,
            y + h / 2.0,
            title,
            ha="center",
            va="center",
            fontsize=title_size,
            fontweight="bold",
            color="#0F172A",
            zorder=3,
        )


def _draw_arrow(
    ax: plt.Axes,
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    color: str = "#475569",
    lw: float = 1.5,
    rad: float = 0.0,
    style: str = "-|>",
    ls: str = "-",
) -> None:
    """
    @definition : Trace une flèche directionnelle entre deux points (p1 -> p2).
    @args/params : ax (Axes), p1/p2 (tuples x, y), color (str), lw (float), rad (courbure), style (str), ls (linestyle).
    @return : None
    """
    # Tracé de la flèche avec éventuellement une légère courbure
    arrow = FancyArrowPatch(
        p1,
        p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle=style,
        mutation_scale=13,
        linewidth=lw,
        linestyle=ls,
        color=color,
        zorder=4,
    )
    ax.add_patch(arrow)


def generate_fig1_architecture(output_path: Path) -> None:
    """
    @definition : Génère le diagramme d'architecture mono-modèle bi-phase (fig1_architecture.png).
    @args/params : output_path (Path) chemin du PNG de sortie.
    @return : None
    """
    fig, ax = plt.subplots(figsize=(13.5, 7.6), dpi=300)
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")
    fig.patch.set_facecolor("white")

    # En-tête du diagramme
    ax.text(
        0.5,
        0.955,
        "PLE Single-Model Two-Phase Hybrid Harness Architecture",
        ha="center",
        va="center",
        fontsize=15.5,
        fontweight="bold",
        color="#0F172A",
    )
    ax.text(
        0.5,
        0.918,
        "google-cloud/gemini-3.8-flash  •  egress: none  •  365 MiB offline bundle  •  strict post-finish grading",
        ha="center",
        va="center",
        fontsize=9.4,
        color="#475569",
    )

    # Enveloppe conteneur serve (lecture seule)
    serve_env = FancyBboxPatch(
        (0.03, 0.25),
        0.68,
        0.62,
        boxstyle="round,pad=0.01,rounding_size=0.02",
        facecolor="#F8FAFC",
        edgecolor="#64748B",
        linewidth=1.5,
        linestyle="--",
        zorder=0,
    )
    ax.add_patch(serve_env)
    ax.text(
        0.048,
        0.848,
        "Serve Container (read-only)  —  serve.py : taskbridge.run(solve)",
        ha="left",
        va="center",
        fontsize=9.0,
        fontweight="bold",
        color="#334155",
    )

    # Enveloppe conteneur tâche (distant)
    task_env = FancyBboxPatch(
        (0.75, 0.25),
        0.22,
        0.62,
        boxstyle="round,pad=0.01,rounding_size=0.02",
        facecolor="#F0FDFA",
        edgecolor=COLOR_TEAL,
        linewidth=1.5,
        linestyle="--",
        zorder=0,
    )
    ax.add_patch(task_env)
    ax.text(
        0.86,
        0.848,
        "Task Container",
        ha="center",
        va="center",
        fontsize=9.2,
        fontweight="bold",
        color=COLOR_TEAL,
    )

    # Ligne supérieure : Phase 1 -> WorkingMemory -> Phase 2 Orchestrator
    _draw_box(
        ax,
        0.055,
        0.61,
        0.19,
        0.19,
        "Phase 1: Explore",
        "2–6 calls • same model\nextract_pdf_cascade (<=3 scans)\nPNG & templates preload\nArchive [DO NOT CITE] tagging",
        COLOR_BLUE_LIGHT,
        COLOR_BLUE,
    )
    _draw_box(
        ax,
        0.275,
        0.61,
        0.16,
        0.19,
        "WorkingMemory",
        "Structured state\n/tmp or .ple_scratch/\ninspected files & facts\nactive constraints (purge old)",
        COLOR_SLATE_LIGHT,
        COLOR_SLATE,
    )
    _draw_box(
        ax,
        0.465,
        0.61,
        0.22,
        0.19,
        "Phase 2: Orchestrator",
        "1 Discipline Skill\n(civil / elec / mech / struct)\n+ Dynamic MoE File Experts\n(docx, xlsx, dxf, ifc)",
        COLOR_PURPLE_LIGHT,
        COLOR_PURPLE,
    )

    # Ligne inférieure dans serve : Compaction + Local Deterministic Hooks
    _draw_box(
        ax,
        0.055,
        0.31,
        0.27,
        0.185,
        "Context Compaction & Caps",
        "COMPACT_AT_TOKENS = 400k (65k chars local)\nPreserves tool-call pairs & [HOOK_AUDIT]\nmax_output_tokens = 8192 • daily 429 fail-fast",
        COLOR_AMBER_LIGHT,
        COLOR_AMBER,
    )
    _draw_box(
        ax,
        0.365,
        0.31,
        0.32,
        0.185,
        "HarnessHookRegistry (No Grader!)",
        "post_tool: [HOOK_AUDIT] • pre_finish gates\nIFC4/EXPRESS • SI metres • DCD_Layout/Networks\nZ1–Z4 parity/provenance • XLSX TBD/formula check\nCircuit-breaker: max_gate_rejections = 3",
        COLOR_RED_LIGHT,
        COLOR_RED,
    )

    # Boîtes dans le conteneur de tâche distant
    _draw_box(
        ax,
        0.77,
        0.635,
        0.18,
        0.165,
        "Remote Tool API",
        "session.exec (bash/py)\nread_file / write_file\nnumpy/scipy/ifcopenshell",
        COLOR_TEAL_LIGHT,
        COLOR_TEAL,
    )
    _draw_box(
        ax,
        0.77,
        0.435,
        0.18,
        0.145,
        "MCP Tool Server",
        "taskbridge.MCPClient\nNextcloud / OpenProject\nMail (rubric tasks)",
        COLOR_TEAL_LIGHT,
        COLOR_TEAL,
    )
    _draw_box(
        ax,
        0.77,
        0.285,
        0.18,
        0.11,
        "Workspace Files",
        "project/ • templates/\noutput/submission.zip",
        "#FFFFFF",
        COLOR_TEAL,
        title_size=9.0,
        sub_size=7.1,
    )

    # Bande inférieure : Proxy modèle & Grader officiel STRICTEMENT post-finish
    _draw_box(
        ax,
        0.055,
        0.065,
        0.39,
        0.125,
        "Official Evaluation Model Proxy",
        "MODEL_PROXY_URL / MODEL_PROXY_KEY  •  single model_api\nAsyncOpenAI(max_retries=5, timeout=1800)  •  usage forwarded",
        COLOR_BLUE_LIGHT,
        COLOR_BLUE,
    )
    _draw_box(
        ax,
        0.545,
        0.065,
        0.405,
        0.125,
        "Official PLE Grader (Strictly Post-Finish)",
        "ZERO grader-in-the-loop (verified by test_no_grader_in_the_loop.py)\nRuns only after finish / taskbridge.Cancelled",
        "#ECFDF5",
        "#047857",
    )

    # Flèches internes de serve
    _draw_arrow(ax, (0.245, 0.705), (0.275, 0.705), COLOR_BLUE)
    _draw_arrow(ax, (0.435, 0.705), (0.465, 0.705), COLOR_PURPLE)
    _draw_arrow(ax, (0.575, 0.61), (0.575, 0.495), COLOR_RED)
    _draw_arrow(ax, (0.48, 0.495), (0.48, 0.61), COLOR_RED, ls="--")
    _draw_arrow(ax, (0.365, 0.402), (0.325, 0.402), COLOR_AMBER, ls="--")
    _draw_arrow(ax, (0.15, 0.495), (0.15, 0.61), COLOR_AMBER, ls="--")

    # Flèches serve <-> conteneur de tâche
    _draw_arrow(ax, (0.685, 0.72), (0.77, 0.72), COLOR_TEAL)
    _draw_arrow(ax, (0.77, 0.675), (0.685, 0.675), COLOR_TEAL, ls="--")
    _draw_arrow(ax, (0.685, 0.64), (0.77, 0.51), COLOR_TEAL)
    _draw_arrow(ax, (0.86, 0.435), (0.86, 0.395), COLOR_TEAL)
    _draw_arrow(ax, (0.86, 0.635), (0.86, 0.58), COLOR_TEAL, ls=":")

    # Flèches vers proxy et grader post-finish
    _draw_arrow(ax, (0.19, 0.31), (0.19, 0.19), COLOR_BLUE)
    _draw_arrow(ax, (0.25, 0.19), (0.25, 0.31), COLOR_BLUE, ls="--")
    _draw_arrow(ax, (0.86, 0.285), (0.80, 0.19), "#047857", lw=1.8)
    ax.text(
        0.845,
        0.222,
        "after finish",
        ha="left",
        va="center",
        fontsize=7.3,
        fontweight="bold",
        color="#047857",
    )

    # Étiquette pour boucle hook
    ax.text(
        0.59,
        0.553,
        "audit / reject",
        ha="left",
        va="center",
        fontsize=7.0,
        color=COLOR_RED,
    )

    fig.tight_layout(pad=0.3)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, facecolor="white")
    plt.close(fig)


def _load_optional_csv_runs(metrics_csv: Path) -> List[Dict[str, str]]:
    """
    @definition : Charge optionnellement un CSV de métriques exportées par eval/run.py.
    @args/params : metrics_csv (Path) chemin du CSV.
    @return : Liste de dictionnaires de lignes CSV.
    """
    # Lecture du fichier CSV encodé en UTF-8
    with metrics_csv.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def generate_fig2_score_vs_tokens(
    output_path: Path, metrics_csv: Optional[Path] = None
) -> None:
    """
    @definition : Génère la courbe score vs appels / coût API mesurés (fig2_score_vs_tokens.png).
    @args/params : output_path (Path) chemin du PNG de sortie, metrics_csv (Path|None) export optionnel Lot 3B.
    @return : None
    """
    fig, (ax_left, ax_right) = plt.subplots(1, 2, figsize=(13.2, 5.5), dpi=300)
    fig.patch.set_facecolor("white")

    # Cas optionnel : surcharge du panneau gauche avec des données réelles Lot 3B
    if metrics_csv is not None and metrics_csv.exists():
        rows = _load_optional_csv_runs(metrics_csv)
        tokens = [float(r.get("total_tokens", r.get("calls", 0))) for r in rows]
        scores = [float(r.get("combined_score", r.get("score", 0))) for r in rows]
        ax_left.scatter(tokens, scores, s=75, color=COLOR_BLUE, alpha=0.85, zorder=3)
        ax_left.set_xlabel("Total Tokens per Task", fontsize=10)
        ax_left.set_ylabel("Combined Score", fontsize=10)
        ax_left.set_title("A. Dev-Set Score vs. Tokens (eval/run.py)", fontsize=11.5, fontweight="bold")
        ax_left.grid(True, linestyle="--", alpha=0.35)
    else:
        # Données strictement mesurées sur data-center-site-model (Rapport technique)
        baseline_runs = [
            (33, 1.000, "f8d7ed9b (no gate)"),
            (100, 1.000, "8d632293 R1"),
            (130, 1.000, "16e74eca (32 geom rej.)"),
        ]
        hybrid_mono_gemini = [
            (40, 0.382, "7f81eec5 (pre-audit)"),
            (42, 1.000, "d4102489 R1"),
            (45, 0.441, "a05dc885 R2"),
            (31, 0.412, "dcc6c199 R3"),
        ]
        hybrid_gemma = [(33, 0.235, "2fd3ebf (gemma4:26b)")]
        bi_model_hist = [(18, 1.000, "8d632293 R1\n(bi-model ref.)")]

        # Tracé des familles de runs
        ax_left.scatter(
            [x for x, _, _ in baseline_runs],
            [y for _, y, _ in baseline_runs],
            s=95,
            marker="s",
            color=COLOR_SLATE,
            label="Baseline_Google (gemini-3.8-flash)",
            zorder=3,
        )
        ax_left.scatter(
            [x for x, _, _ in hybrid_mono_gemini],
            [y for _, y, _ in hybrid_mono_gemini],
            s=115,
            marker="o",
            color=COLOR_BLUE,
            label="Hybrid Mono-Model (gemini-3.8-flash)",
            zorder=4,
        )
        ax_left.scatter(
            [x for x, _, _ in hybrid_gemma],
            [y for _, y, _ in hybrid_gemma],
            s=115,
            marker="D",
            color=COLOR_TEAL,
            label="Hybrid Mono-Model (gemma4:26b, $0 GPU)",
            zorder=4,
        )
        ax_left.scatter(
            [x for x, _, _ in bi_model_hist],
            [y for _, y, _ in bi_model_hist],
            s=120,
            marker="^",
            color=COLOR_AMBER,
            label="Historical Bi-Model (flash+argon, ref.)",
            zorder=4,
        )

        # Ligne moyenne des 3 runs mono-modèle Dec 12 (après Gates -> Skills)
        ax_left.axhline(0.618, color=COLOR_BLUE, linestyle=":", linewidth=1.2, alpha=0.8)
        ax_left.text(
            133,
            0.635,
            "Dec 12 avg: 0.618\n(39.3 calls)",
            ha="right",
            va="bottom",
            fontsize=7.6,
            color=COLOR_BLUE,
        )

        # Annotations propres sans chevauchement
        ax_left.annotate("33c (no gate)", (33, 1.000), xytext=(22, 0.855), fontsize=7.2, color=COLOR_SLATE,
                         arrowprops={"arrowstyle": "->", "color": COLOR_SLATE, "lw": 0.7})
        ax_left.annotate("100c", (100, 1.000), xytext=(95, 0.915), fontsize=7.2, color=COLOR_SLATE)
        ax_left.annotate("130c\n(32 geom rej.)", (130, 1.000), xytext=(111, 0.855), fontsize=7.2, color=COLOR_SLATE)
        ax_left.annotate("18c (hist.)", (18, 1.000), xytext=(12, 0.89), fontsize=7.1, color=COLOR_AMBER)
        ax_left.annotate("42c (17/17)", (42, 1.000), xytext=(48, 0.97), fontsize=7.4, fontweight="bold", color=COLOR_BLUE)
        ax_left.annotate("45c (15/17)", (45, 0.441), xytext=(51, 0.46), fontsize=7.2, color=COLOR_BLUE)
        ax_left.annotate("31c (14/17)", (31, 0.412), xytext=(14, 0.45), fontsize=7.2, color=COLOR_BLUE)
        ax_left.annotate("40c pre-audit\n(13/17)", (40, 0.382), xytext=(48, 0.30), fontsize=7.1, color=COLOR_BLUE)
        ax_left.annotate("33c gemma4\n(8/17)", (33, 0.235), xytext=(42, 0.16), fontsize=7.2, color=COLOR_TEAL)

        ax_left.set_xlim(5, 140)
        ax_left.set_ylim(0.05, 1.12)
        ax_left.set_xlabel("Model Calls per Run (proxy for token budget)", fontsize=10)
        ax_left.set_ylabel("Official Grader Combined Score", fontsize=10)
        ax_left.set_title("A. Score vs. Calls — data-center-site-model", fontsize=11.5, fontweight="bold")
        ax_left.grid(True, linestyle="--", alpha=0.35)
        ax_left.legend(loc="lower right", fontsize=7.4, frameon=True, facecolor="white", framealpha=0.92)

    # Panneau B : Coût API réel ($) vs score (4 runs mono-modèle gemini-3.8-flash, 12 déc.)
    cost_runs = [
        (0.66, 0.412, "R3 • 14/17\n31 calls • 377s", (0, 18)),
        (0.82, 0.382, "Pre-audit • 13/17\n40 calls • 396s", (10, -34)),
        (1.11, 0.441, "R2 • 15/17\n45 calls • 475s", (12, 18)),
        (1.45, 1.000, "R1 • 17/17 FEASIBLE\n42 calls • 752s", (-16, -34)),
    ]
    xs = [c[0] for c in cost_runs]
    ys = [c[1] for c in cost_runs]
    colors = [COLOR_SLATE if "Pre-audit" in c[2] else COLOR_BLUE for c in cost_runs]

    ax_right.scatter(xs, ys, s=140, c=colors, zorder=4, edgecolors="white", linewidth=1.2)
    for x, y, label, (dx, dy) in cost_runs:
        ax_right.annotate(
            label,
            (x, y),
            textcoords="offset points",
            xytext=(dx, dy),
            fontsize=7.5,
            color="#1E293B",
            ha="center",
            bbox={"boxstyle": "round,pad=0.24", "facecolor": "#F8FAFC", "edgecolor": "#CBD5E1", "lw": 0.75},
        )

    # Zone d'exploitation moyenne Dec 12
    ax_right.axvline(1.07, color=COLOR_BLUE, linestyle=":", linewidth=1.2, alpha=0.8)
    ax_right.text(1.085, 0.13, "Mean cost: $1.07/run\n(Dec 12 series)", fontsize=7.6, color=COLOR_BLUE, va="bottom")

    # Note méthodologique Lot 3B placée en haut à gauche (zone vide)
    ax_right.text(
        0.03,
        0.96,
        "Gemma 4 26B local runs: $0 API cost\nFull 29-task token curve pending Lot 3B\n(regenerate via --metrics-csv)",
        transform=ax_right.transAxes,
        ha="left",
        va="top",
        fontsize=7.3,
        color="#475569",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F8FAFC", "edgecolor": "#CBD5E1", "lw": 0.8},
    )

    ax_right.set_xlim(0.45, 1.65)
    ax_right.set_ylim(0.05, 1.15)
    ax_right.set_xlabel("Measured Kaggle Proxy Cost per Run (USD)", fontsize=10)
    ax_right.set_ylabel("Official Grader Combined Score", fontsize=10)
    ax_right.set_title("B. Score vs. API Cost — Mono-Model Gemini 3.8 Flash", fontsize=11.5, fontweight="bold")
    ax_right.grid(True, linestyle="--", alpha=0.35)

    for ax in (ax_left, ax_right):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(
        "Efficiency & Cost Scaling on Public PLE Dev Tasks (Measured Runs Only)",
        fontsize=13.5,
        fontweight="bold",
        color="#0F172A",
        y=0.99,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, facecolor="white")
    plt.close(fig)


def generate_fig3_dev_failures(output_path: Path) -> None:
    """
    @definition : Génère l'analyse des échecs et de l'impact des hooks sur les 4 spécialités (fig3_dev_failures.png).
    @args/params : output_path (Path) chemin du PNG de sortie.
    @return : None
    """
    fig, (ax_a, ax_b) = plt.subplots(
        1,
        2,
        figsize=(14.4, 6.0),
        dpi=300,
        gridspec_kw={"width_ratios": [1.12, 1.0], "wspace": 0.50},
    )
    fig.patch.set_facecolor("white")

    # Panneau A : Cascade de déblocage par hooks déterministes (data-center-site-model, gemma4:26b)
    stages = [
        "479ab53  units:not_metre\n(0.001 m vs 1.0 m)",
        "d5b42a0  no_body (x5)\n(EXTRACTION_FAILED)",
        "f9753a5  DCD_Layout\nmissing (x21)",
        "e870841  gfa_mismatch\n(x2 multi-storey)",
        "53e4045  no_overlap +\nroad crossings",
        "5505efa–0042b7c  storey\nelevations (Check D2)",
        "48baee8  road clear +\naspect > 2.5",
        "2fd3ebf  3_constraints\n(8/17 PASS • score 0.235)",
    ]
    # Niveau de couche atteint (échelle ordinale 0..5)
    layer_reached = [0.6, 1.3, 2.1, 2.5, 3.2, 2.8, 3.7, 4.7]
    bar_colors = [
        COLOR_RED,
        COLOR_RED,
        COLOR_AMBER,
        COLOR_AMBER,
        COLOR_PURPLE,
        COLOR_AMBER,
        COLOR_PURPLE,
        COLOR_TEAL,
    ]
    y_pos = list(range(len(stages)))
    bars = ax_a.barh(y_pos, layer_reached, color=bar_colors, height=0.66, alpha=0.90, edgecolor="white")
    ax_a.set_yticks(y_pos)
    ax_a.set_yticklabels(stages, fontsize=8.0, color="#1E293B")
    ax_a.invert_yaxis()
    ax_a.set_xlim(0.0, 6.05)
    ax_a.set_xticks([0.6, 1.5, 2.5, 3.5, 4.7])
    ax_a.set_xticklabels(["IFC\nFile", "Extract", "Schema/\nSemantics", "Geometry\n(L2)", "Constraints\n(L3)"], fontsize=8.0)
    ax_a.set_title("A. Gate Waterfall Cleared by Local Hooks\n(data-center-site-model, gemma4:26b)", fontsize=11.0, fontweight="bold")
    ax_a.grid(axis="x", linestyle="--", alpha=0.35)
    ax_a.spines["top"].set_visible(False)
    ax_a.spines["right"].set_visible(False)

    # Annotations à droite des barres
    labels_right = ["L0", "L1a", "L1b", "L1b", "L2", "L1b", "L2", "PASS L1+L2"]
    for bar, txt in zip(bars, labels_right):
        ax_a.text(
            bar.get_width() + 0.08,
            bar.get_y() + bar.get_height() / 2.0,
            txt,
            va="center",
            ha="left",
            fontsize=7.3,
            fontweight="bold",
            color="#334155",
        )

    # Panneau B : Impact normalisé des hooks / MoE sur les 4 spécialités PLE
    metrics = [
        "MEP Routing\nclashes (11,935 → 1)",
        "MEP Routing\nLLM calls (75 → 45)",
        "MV Study (Gemma 4)\nscore (0.0016 → 0.0034)",
        "MV Study (Gemini 3.8)\nscore (0.0096 → 0.0192)",
        "MV Study (Gemma 4)\nregister rows (1 → 40)",
        "Wind Diaphragm\nPDF size (62 B → 27.1 KB)",
    ]
    # Variation relative / facteur exprimé en pourcentage de progression ou réduction
    # On trace une échelle lisible 0–100% représentant le taux d'amélioration (normalisé) avec valeurs exactes
    pct_score = [99.99, 40.0, 52.2, 49.8, 97.5, 99.8]
    colors_b = [COLOR_TEAL, COLOR_TEAL, COLOR_BLUE, COLOR_BLUE, COLOR_PURPLE, COLOR_AMBER]
    exact_tags = [
        "-99.99% clashes",
        "-40% calls",
        "+109% score",
        "+99% score (38 calls)",
        "40x rows (5/5 formulas)",
        "437x PDF (zip 85 KB)*",
    ]

    yb = list(range(len(metrics)))
    bars_b = ax_b.barh(yb, pct_score, color=colors_b, height=0.62, alpha=0.88, edgecolor="white")
    ax_b.set_yticks(yb)
    ax_b.set_yticklabels(metrics, fontsize=8.1, color="#1E293B")
    ax_b.invert_yaxis()
    ax_b.set_xlim(0.0, 158.0)
    ax_b.set_xlabel("Normalized Improvement: |new − old| / max(old, new) × 100 (%)", fontsize=9.0)
    ax_b.set_title("B. Measured Hook & MoE Impact\n(4/4 PLE Specialties Covered)", fontsize=11.0, fontweight="bold")
    ax_b.grid(axis="x", linestyle="--", alpha=0.35)
    ax_b.spines["top"].set_visible(False)
    ax_b.spines["right"].set_visible(False)

    for bar, tag in zip(bars_b, exact_tags):
        ax_b.text(
            bar.get_width() + 2.0,
            bar.get_y() + bar.get_height() / 2.0,
            tag,
            va="center",
            ha="left",
            fontsize=7.6,
            fontweight="bold",
            color="#0F172A",
        )

    fig.text(
        0.5,
        0.014,
        "*Structural wind-diaphragm-shear score remained 0.0 (23/23 placeholder rows) → triggered TBD/TODO Excel cell rejection hook (commit 8f70022).",
        ha="center",
        va="bottom",
        fontsize=7.8,
        color="#475569",
        style="italic",
    )

    fig.suptitle(
        "Dev-Set Failure Breakdown & Verified Engineering-Hook Interventions",
        fontsize=13.5,
        fontweight="bold",
        color="#0F172A",
        y=0.975,
    )
    fig.subplots_adjust(left=0.175, right=0.975, top=0.84, bottom=0.14, wspace=0.50)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300, facecolor="white")
    plt.close(fig)


def main() -> None:
    """
    @definition : Point d'entrée CLI générant les 3 figures du writeup Stage 1.
    @args/params : Arguments CLI optionnels (--output-dir, --metrics-csv).
    @return : None
    """
    parser = argparse.ArgumentParser(description="Generate Stage 1 PLE writeup figures.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("graphics"),
        help="Target directory for generated PNG files.",
    )
    parser.add_argument(
        "--metrics-csv",
        type=Path,
        default=None,
        help="Optional eval/run.py CSV export to populate Figure 2A with full token counts.",
    )
    args = parser.parse_args()

    out_dir: Path = args.output_dir
    generate_fig1_architecture(out_dir / "fig1_architecture.png")
    generate_fig2_score_vs_tokens(out_dir / "fig2_score_vs_tokens.png", args.metrics_csv)
    generate_fig3_dev_failures(out_dir / "fig3_dev_failures.png")
    print(f"Generated 3 figures in {out_dir.resolve()}")


if __name__ == "__main__":
    main()
