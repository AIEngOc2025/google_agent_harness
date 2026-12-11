"""Routeur de skills d'ingénierie par discipline pour la Phase 2 du harnais PLE."""

import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SKILLS_ROOT = Path(__file__).resolve().parent / "skills"

DISCIPLINE_SKILL_DIRS: Dict[str, str] = {
    "civil": "ple_civil_engineering",
    "electrical": "ple_electrical_engineering",
    "mechanical": "ple_mechanical_engineering",
    "structural": "ple_structural_engineering",
}

DISCIPLINE_NAMES: Dict[str, str] = {
    "civil": "ple-civil-engineering",
    "electrical": "ple-electrical-engineering",
    "mechanical": "ple-mechanical-engineering",
    "structural": "ple-structural-engineering",
}

# Mots-clés pondérés par discipline issus de la caractérisation des 29 tâches PLE
DISCIPLINE_KEYWORDS: Dict[str, Tuple[Tuple[str, int], ...]] = {
    "structural": (
        ("structural engineering", 12),
        ("diaphragm shear", 10),
        ("shear-wall", 9),
        ("shear wall", 9),
        ("roof deck", 10),
        ("roof-deck", 10),
        ("open-web steel joist", 8),
        ("engineer-of-record", 9),
        ("eor review", 10),
        ("eor_revision", 10),
        ("seismic diaphragm", 10),
        ("wind diaphragm", 10),
        ("sidelap", 7),
        ("b-36", 6),
        ("asce 7", 4),
        ("collector", 3),
        ("chord", 3),
    ),
    "electrical": (
        ("electrical engineering", 12),
        ("division 26", 10),
        ("13.8 kv", 10),
        ("mv conveyance", 10),
        ("conveyance study", 8),
        ("wire schedule", 10),
        ("voltage drop", 9),
        ("ampacity", 9),
        ("duct-bank", 8),
        ("duct bank", 8),
        ("backfeed", 10),
        ("energization", 9),
        ("permission-to-operate", 10),
        ("permission to operate", 10),
        ("witness-test", 9),
        ("witness test", 9),
        ("interconnection", 9),
        ("feeder capacity", 10),
        ("device takeoff", 10),
        ("solar", 7),
        ("pv system", 8),
        ("nfpa 70", 7),
        ("lv_cable_sizing", 10),
        ("one-line", 6),
    ),
    "mechanical": (
        ("mechanical engineering", 12),
        ("mep routing", 10),
        ("mep_routing", 10),
        ("condenser-water", 10),
        ("condenser water", 10),
        ("heat rejection", 10),
        ("cooling water", 10),
        ("process cooling", 10),
        ("flushing and passivation", 10),
        ("passivation", 8),
        ("fire-resistance", 9),
        ("fire-simulation", 10),
        ("fire simulation", 10),
        ("firefoam", 10),
        ("openfoam", 9),
        ("les fire", 10),
        ("mesh-resolution", 9),
        ("mesh resolution", 9),
        ("chiller", 7),
        ("cooling tower", 8),
        ("ashrae", 6),
        ("astm e119", 8),
    ),
    "civil": (
        ("civil engineering", 12),
        ("spread footing", 9),
        ("aggregate pier", 10),
        ("foundation_strategy", 10),
        ("footing settlement", 10),
        ("shoring design", 10),
        ("shoring", 7),
        ("excavation", 5),
        ("fill compaction", 10),
        ("compaction testing", 9),
        ("slab-on-grade", 7),
        ("emergency spillway", 10),
        ("spillway", 8),
        ("street-tree", 9),
        ("landscape", 7),
        ("engineer's estimate", 10),
        ("bond conversation", 8),
        ("site design as an ifc", 10),
        ("data-center site design", 10),
        ("model.ifc", 10),
        ("ifc_contract", 10),
        ("ifcsite", 8),
        ("wetland", 7),
        ("berm", 6),
        ("frame extension", 10),
        ("constructability_4d", 10),
        ("geotechnical", 6),
        ("proctor", 7),
        ("astm d1557", 7),
    ),
}

EXPLICIT_TAG_RE = re.compile(
    r"\bDISCIPLINE\s*[:=]\s*(civil|electrical|mechanical|structural)\b",
    re.IGNORECASE,
)


def normalize_discipline_hint(hint: Optional[str]) -> Optional[str]:
    """
    @definition : normalise un indice textuel de discipline vers une clé canonique
    @args/params : hint (Optional[str]) libellé libre de domaine ou discipline
    @return : Optional[str] clé parmi ('civil', 'electrical', 'mechanical', 'structural') ou None
    """
    # vérification de présence d'un indice non vide
    if not hint:
        return None
    lowered = hint.strip().lower()
    for key in DISCIPLINE_SKILL_DIRS:
        if key in lowered:
            return key
    # prise en charge des libellés français éventuels
    french_map = {
        "génie civil": "civil",
        "électrique": "electrical",
        "electrique": "electrical",
        "mécanique": "mechanical",
        "mecanique": "mechanical",
        "structure": "structural",
    }
    for token, canonical in french_map.items():
        if token in lowered:
            return canonical
    return None


def detect_engineering_discipline(
    instruction: str,
    file_paths: Optional[Sequence[str]] = None,
    domain_hint: Optional[str] = None,
    exploration_summary: str = "",
) -> str:
    """
    @definition : détermine la discipline d'ingénierie PLE d'une tâche
    @args/params : instruction (str), file_paths, domain_hint, exploration_summary (str)
    @return : str discipline détectée ('civil', 'electrical', 'mechanical' ou 'structural')
    """
    # 1. priorité à un indice explicite de domaine (catalogue ou configuration)
    normalized = normalize_discipline_hint(domain_hint)
    if normalized is not None:
        return normalized

    # 2. calcul lexical déterministe sur l'énoncé et les chemins de fichiers
    joined_paths = " ".join(file_paths or [])
    base_corpus = f"{instruction}\n{joined_paths}".lower()
    base_scores: Dict[str, int] = {key: 0 for key in DISCIPLINE_SKILL_DIRS}
    for discipline, patterns in DISCIPLINE_KEYWORDS.items():
        for phrase, weight in patterns:
            if phrase in base_corpus:
                base_scores[discipline] += weight
    best_base = max(base_scores, key=lambda k: base_scores[k])

    # 3. balise DISCIPLINE explicite produite par la Phase 1 (sauf preuve lexicale forte)
    if exploration_summary:
        tag_match = EXPLICIT_TAG_RE.search(exploration_summary)
        if tag_match:
            tagged = tag_match.group(1).lower()
            if base_scores[best_base] >= 18 and (
                base_scores[best_base] - base_scores[tagged] >= 10
            ):
                return best_base
            return tagged

    # 4. scoring lexical pondéré complet (énoncé + résumé Phase 1 + chemins)
    corpus = f"{base_corpus}\n{exploration_summary}".lower()

    scores: Dict[str, int] = {key: 0 for key in DISCIPLINE_SKILL_DIRS}
    for discipline, patterns in DISCIPLINE_KEYWORDS.items():
        for phrase, weight in patterns:
            if phrase in corpus:
                scores[discipline] += weight

    # sélection du score maximal avec repli déterministe sur 'civil'
    best_discipline = max(scores, key=lambda k: scores[k])
    if scores[best_discipline] <= 0:
        return "civil"
    return best_discipline


def strip_yaml_frontmatter(markdown_text: str) -> str:
    """
    @definition : retire l'en-tête YAML éventuel d'un fichier SKILL.md
    @args/params : markdown_text (str) contenu brut du fichier SKILL.md
    @return : str corps Markdown prêt à être injecté dans un prompt système
    """
    # détection d'un bloc frontmatter délimité par '---'
    stripped = markdown_text.lstrip()
    if not stripped.startswith("---"):
        return markdown_text.strip()
    lines: List[str] = stripped.splitlines()
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[idx + 1:]).strip()
    return markdown_text.strip()


def load_discipline_skill(
    discipline: str, skills_root: Path = SKILLS_ROOT
) -> str:
    """
    @definition : charge le contenu Markdown de la skill associée à une discipline
    @args/params : discipline (str) clé canonique, skills_root (Path) dossier racine des skills
    @return : str instructions spécialisées de la discipline pour le modèle final
    """
    # validation de la discipline demandée
    canonical = normalize_discipline_hint(discipline)
    if canonical is None or canonical not in DISCIPLINE_SKILL_DIRS:
        raise ValueError(f"Discipline d'ingénierie inconnue : {discipline!r}")

    # lecture du fichier SKILL.md sur disque
    skill_file = skills_root / DISCIPLINE_SKILL_DIRS[canonical] / "SKILL.md"
    if not skill_file.is_file():
        raise FileNotFoundError(f"Skill introuvable : {skill_file}")

    raw_text = skill_file.read_text(encoding="utf-8")
    return strip_yaml_frontmatter(raw_text)


def build_phase2_system_prompt(
    base_prompt: str,
    instruction: str,
    file_paths: Optional[Sequence[str]] = None,
    exploration_summary: str = "",
    domain_hint: Optional[str] = None,
    skills_root: Path = SKILLS_ROOT,
) -> Dict[str, str]:
    """
    @definition : assemble le prompt système de Phase 2 enrichi par la skill de discipline
    @args/params : base_prompt, instruction, file_paths, exploration_summary, domain_hint
    @return : Dict[str, str] dictionnaire {'discipline', 'skill_name', 'system_prompt'}
    """
    # détection de la discipline et chargement de la skill correspondante
    discipline = detect_engineering_discipline(
        instruction=instruction,
        file_paths=file_paths,
        domain_hint=domain_hint,
        exploration_summary=exploration_summary,
    )
    skill_body = load_discipline_skill(discipline, skills_root=skills_root)
    skill_name = DISCIPLINE_NAMES[discipline]

    # composition du prompt système pour le modèle de raisonnement final
    composed = (
        f"{base_prompt.rstrip()}\n\n"
        f"--- SKILL SPÉCIALISÉE ACTIVÉE : {skill_name} ({discipline.upper()}) ---\n"
        f"{skill_body}"
    )
    return {
        "discipline": discipline,
        "skill_name": skill_name,
        "system_prompt": composed,
    }
