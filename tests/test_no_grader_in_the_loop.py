from pathlib import Path

# Répertoires et fichiers du solveur à auditer contre le grader-in-the-loop
ROOT_DIR = Path(__file__).resolve().parent.parent
SOLVER_FILES = [
    ROOT_DIR / "harness.py",
    ROOT_DIR / "serve.py",
]
SOLVER_DIRS = [
    ROOT_DIR / "src",
    ROOT_DIR / "adk-ple-harness" / "app",
]
FORBIDDEN_MARKERS = (
    "GRADER_ACCEPTANCE_GATE",
    "grader_checker",
    "frontier_eval",
    "grader_in_the_loop",
)


def _iter_python_files():
    """
    @definition : Liste les fichiers Python du solveur à contrôler.
    @args/params : Aucun.
    @return : Liste d'objets Path pointant vers les fichiers Python.
    """
    files = [path for path in SOLVER_FILES if path.exists()]
    # Parcours récursif des dossiers du solveur
    for directory in SOLVER_DIRS:
        if directory.exists():
            files.extend(sorted(directory.rglob("*.py")))
    return files


def test_no_grader_in_the_loop():
    """
    @definition : Vérifie qu'aucun fichier du solveur ne référence le grader officiel.
    @args/params : Aucun.
    @return : None (lève AssertionError si un marqueur interdit est détecté).
    """
    violations = []
    for py_file in _iter_python_files():
        content = py_file.read_text(encoding="utf-8")
        # Recherche des marqueurs liés au grader-in-the-loop
        for marker in FORBIDDEN_MARKERS:
            if marker in content:
                violations.append(f"{py_file.relative_to(ROOT_DIR)}: {marker}")
    assert not violations, f"Grader-in-the-loop détecté : {violations}"
