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


# Groupes d'outils exposés aux différentes variantes d'agents
READ_ONLY_TOOLS = [list_workspace_files, read_workspace_file]
EXPLORER_TOOLS = READ_ONLY_TOOLS + [execute_command]
ALL_TOOLS = READ_ONLY_TOOLS + [write_workspace_file, execute_command]
