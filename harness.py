"""Orchestrateur principal compatible avec taskbridge.Session (RPC distant) et src/."""

import os
import re
import sys
import json
import shlex
import time
import uuid
import asyncio
import base64
import inspect
import tempfile
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import openai
import taskbridge

from src.prompt import (
    SYSTEM_PROMPT,
    EXPLORATION_SYSTEM_PROMPT,
    REASONING_SYSTEM_PROMPT,
)
from src.skill_router import build_phase2_system_prompt
from src.working_memory import WorkingMemory
from src.tools import (
    list_workspace_files,
    read_workspace_file,
    write_workspace_file,
    execute_python_code,
    inspect_excel_file,
    read_excel_sheet,
    inspect_pdf_file,
    read_pdf_pages,
    search_pdf_text,
    extract_pdf_cascade,
    inspect_image,
    IMAGE_EXTENSIONS,
)
from src.ple_hybrid_harness import (
    PLEHarnessConfig,
    DocumentMetadataIndexer,
    HardConstraintGateVerifier,
    DeliverablePackager,
    build_default_hooks,
)


class AgentError(RuntimeError):
    """Exception levée en cas d'échec ou de dépassement des limites de l'agent."""


TOOL_FUNCTIONS: Dict[str, Callable[..., Any]] = {
    "list_workspace_files": list_workspace_files,
    "read_workspace_file": read_workspace_file,
    "write_workspace_file": write_workspace_file,
    "execute_python_code": execute_python_code,
    "inspect_excel_file": inspect_excel_file,
    "read_excel_sheet": read_excel_sheet,
    "inspect_pdf_file": inspect_pdf_file,
    "read_pdf_pages": read_pdf_pages,
    "search_pdf_text": search_pdf_text,
    "extract_pdf_cascade": extract_pdf_cascade,
    "inspect_image": inspect_image,
}


def get_openai_tools_schema() -> List[Dict[str, Any]]:
    """Définit le schéma Function Calling pour taskbridge et src/tools.py."""
    return [
        {
            "type": "function",
            "function": {
                "name": "bash",
                "description": (
                    "Exécute une commande shell bash dans le conteneur de la tâche "
                    "(limite 120 s par défaut) et retourne code de sortie et sortie texte."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "Commande shell bash"},
                        "timeout_sec": {
                            "type": "integer",
                            "description": "Délai maximal en secondes (défaut: 120)",
                        },
                    },
                    "required": ["command"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_file",
                "description": "Lit un fichier texte dans l'espace de travail de la tâche.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Chemin relatif du fichier"}
                    },
                    "required": ["path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "Écrit un fichier dans l'espace de travail de la tâche.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Chemin relatif du fichier"},
                        "content": {"type": "string", "description": "Contenu textuel à écrire"},
                    },
                    "required": ["path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "list_workspace_files",
                "description": "Liste récursivement tous les fichiers du répertoire de travail.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "base_dir": {"type": "string", "description": "Dossier racine (défaut: '.')"}
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_workspace_file",
                "description": "Lit le contenu textuel d'un fichier.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du fichier"},
                        "max_lines": {"type": "integer", "description": "Nombre max de lignes"},
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "write_workspace_file",
                "description": "Écrit ou met à jour le contenu d'un fichier livrable.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin de destination"},
                        "content": {"type": "string", "description": "Contenu à écrire"},
                    },
                    "required": ["file_path", "content"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "execute_python_code",
                "description": "Exécute du code Python pour des calculs physiques ou la génération de livrables.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code": {"type": "string", "description": "Code Python complet"},
                        "timeout_seconds": {"type": "integer", "description": "Délai limite en secondes"},
                    },
                    "required": ["code"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "inspect_excel_file",
                "description": "Analyse les onglets et colonnes d'un classeur Excel.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du fichier Excel"},
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_excel_sheet",
                "description": "Lit une feuille Excel au format markdown.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du fichier Excel"},
                        "sheet_name": {"type": "string", "description": "Nom de la feuille"},
                        "max_rows": {"type": "integer", "description": "Nombre max de lignes"},
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "inspect_pdf_file",
                "description": "Extrait les métadonnées et le nombre de pages d'un PDF.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du document PDF"},
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "read_pdf_pages",
                "description": "Extrait le texte d'une plage de pages d'un PDF.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du PDF"},
                        "start_page": {"type": "integer", "description": "Page de début"},
                        "end_page": {"type": "integer", "description": "Page de fin"},
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "search_pdf_text",
                "description": "Recherche des occurrences textuelles dans un PDF.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du PDF"},
                        "query": {"type": "string", "description": "Mot-clé recherché"},
                        "max_matches": {"type": "integer", "description": "Nombre max de résultats"},
                    },
                    "required": ["file_path", "query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "extract_pdf_cascade",
                "description": (
                    "Extrait texte et tableaux PDF via une cascade à 2 niveaux "
                    "(Niveau 1 rapide PyMuPDF+pdfplumber ; Niveau 2 fallback ciblé "
                    "Docling/rendu PNG sur 1 à 3 pages scannées ou corrompues)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du PDF"},
                        "start_page": {"type": "integer", "description": "Page de début (1-indexée)"},
                        "end_page": {"type": "integer", "description": "Page de fin incluse"},
                        "max_fallback_pages": {
                            "type": "integer",
                            "description": "Nombre max de pages en fallback Niveau 2 (défaut: 3)",
                        },
                        "force_fallback": {
                            "type": "boolean",
                            "description": "Forcer le fallback Niveau 2 sur la plage ciblée",
                        },
                    },
                    "required": ["file_path"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "inspect_image",
                "description": (
                    "Charge une image (.png, .jpg, .webp) pour inspection visuelle "
                    "multimodale directe (plans, grilles, coupes Z, rendus PDF)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "file_path": {"type": "string", "description": "Chemin du fichier image"},
                        "max_side_px": {
                            "type": "integer",
                            "description": "Côté maximal en pixels après redimensionnement (défaut: 1600)",
                        },
                    },
                    "required": ["file_path"],
                },
            },
        },
    ]


def _resolve_path(raw_path: str, work_dir: Path) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (work_dir / p)


def _format_image_tool_summary(
    img_payload: Dict[str, Any],
    image_sink: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """
    @definition : enregistre une image dans image_sink et retourne un résumé texte court pour le rôle tool
    @args/params : img_payload (Dict[str, Any]), image_sink (Optional[List[Dict[str, Any]]])
    @return : str résumé lisible sans chaîne base64
    """
    if image_sink is not None:
        image_sink.append(img_payload)
    return (
        f"Image chargée pour inspection visuelle : {img_payload['file_name']} "
        f"({img_payload['orig_width']}x{img_payload['orig_height']} px, "
        f"transmis en {img_payload['width']}x{img_payload['height']} px)."
    )


def _select_preload_images(
    rel_paths: List[str], max_images: int = 2
) -> List[str]:
    """
    @definition : Sélectionne jusqu'à max_images planches clés à précharger sur un workspace uniquement visuel.
    @args/params : rel_paths (List[str]) - fichiers du workspace ; max_images (int) - plafond d'images.
    @return : List[str] - chemins relatifs priorisés (A-101, A-301) ou liste vide si documents texte/DAO présents.
    """
    if any(
        p.lower().endswith((".pdf", ".dxf", ".xlsx", ".xlsm")) for p in rel_paths
    ):
        return []

    candidates: List[str] = []
    for p in sorted(rel_paths):
        low = p.lower()
        name_low = Path(p).name.lower()
        if Path(p).suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if low.startswith(("output/", "submission/")):
            continue
        if any(tok in name_low for tok in ("debug", "summary", "preview")):
            continue
        candidates.append(p)

    def _priority(rel_path: str) -> tuple:
        # Prioriser le plan d'implantation (A-101) puis la coupe verticale (A-301)
        name_low = Path(rel_path).name.lower()
        if "a-101" in name_low or "a101" in name_low:
            return (0, rel_path)
        if "a-301" in name_low or "a301" in name_low:
            return (1, rel_path)
        return (2, rel_path)

    candidates.sort(key=_priority)
    # Précharger dès qu'il y a un jeu multi-planches (>= 2 images) ou un plan architectural clé (A-101)
    has_key_sheet = any(
        "a-101" in Path(c).name.lower() or "a101" in Path(c).name.lower()
        for c in candidates
    )
    if len(candidates) < 2 and not has_key_sheet:
        return []
    return candidates[:max(0, max_images)]


def _load_ifc_contract_snippet(
    work_dir: Path, rel_paths: List[str], max_bytes: int = 12000
) -> Optional[tuple[str, str]]:
    """
    @definition : Charge automatiquement ifc_contract.md (<= max_bytes) pour l'injecter en Phase 1 et Phase 2.
    @args/params : work_dir (Path), rel_paths (List[str]), max_bytes (int) - taille maximale autorisée.
    @return : Optional[tuple[str, str]] - (chemin relatif, contenu texte) ou None si absent/trop volumineux.
    """
    matches = [p for p in sorted(rel_paths) if Path(p).name.lower() == "ifc_contract.md"]
    if not matches:
        return None
    # Prioriser docs/ifc_contract.md si plusieurs fichiers portent ce nom
    matches.sort(key=lambda p: (0 if p.lower() == "docs/ifc_contract.md" else 1, p))
    rel_contract = matches[0]
    contract_path = work_dir / rel_contract
    try:
        if not contract_path.is_file() or contract_path.stat().st_size > max_bytes:
            return None
        return (rel_contract, contract_path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None


def _build_templates_and_active_docs_block(
    work_dir: Path, rel_paths: List[str], max_readme_chars: int = 2000
) -> str:
    """
    @definition : Construit un bloc compact listant les templates/, documents actifs project/ et distracteurs archivés.
    @args/params : work_dir (Path), rel_paths (List[str]), max_readme_chars (int).
    @return : str - bloc texte injecté en Phase 1 et Phase 2 (vide si aucun template/projet).
    """
    templates = [p for p in sorted(rel_paths) if p.startswith("templates/")]
    project_files = [p for p in sorted(rel_paths) if p.startswith("project/")]
    if not templates and not project_files:
        return ""

    obsolete_tokens = ("SUPERSEDED", "CANCELLED", "OBSOLETE", "VOID", "ARCHIVED")
    active_docs: List[str] = []
    archived_docs: List[str] = []
    for p in project_files:
        if "90_archive" in p.lower() or any(t in p.upper() for t in obsolete_tokens):
            archived_docs.append(p)
        else:
            active_docs.append(p)

    lines: List[str] = ["\n\n[INVENTAIRE TEMPLATES & DOCUMENTS PROJET]"]
    if templates:
        lines.append(
            "Templates obligatoires à copier comme base (NE PAS recréer à partir de zéro) :"
        )
        for tpl in templates[:20]:
            lines.append(f"- {tpl}")
        readme_path = work_dir / "templates" / "README.txt"
        if readme_path.is_file():
            try:
                readme_txt = readme_path.read_text(encoding="utf-8", errors="replace").strip()
                if readme_txt:
                    lines.append(
                        f"templates/README.txt :\n{readme_txt[:max_readme_chars]}"
                    )
            except OSError:
                pass
    if active_docs:
        lines.append(
            "Documents ACTIFS à lire et citer par leur vrai ID dans constraint_register :"
        )
        for doc in active_docs[:40]:
            lines.append(f"- {doc}")
    if archived_docs:
        lines.append("Archives / distracteurs (NE JAMAIS CITER) :")
        for doc in archived_docs[:20]:
            lines.append(f"- {doc} [DO NOT CITE]")
    return "\n".join(lines)


def _build_multimodal_user_message(images: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    @definition : construit un message utilisateur OpenAI contenant texte + blocs image_url base64
    @args/params : images (List[Dict[str, Any]]) liste de payloads __ple_image__
    @return : Dict[str, Any] message OpenAI multimodal prêt pour chat.completions
    """
    parts: List[Dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "Inspection visuelle des planches/images demandées "
                "(extrais avec précision dimensions, grilles, étiquettes, cotes Z et points d'entrée) :"
            ),
        }
    ]
    for img in images:
        parts.append(
            {
                "type": "text",
                "text": (
                    f"[{img['file_name']} — "
                    f"{img['orig_width']}x{img['orig_height']} px]"
                ),
            }
        )
        parts.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:{img['mime_type']};base64,{img['base64_png']}"
                },
            }
        )
    return {"role": "user", "content": parts}


async def _discover_mcp_tools(
    session: Any,
) -> tuple[List[Dict[str, Any]], Dict[str, tuple[Any, str]]]:
    """
    @definition : Découvre les outils exposés par les serveurs MCP de taskbridge.Session via Session.http.
    @args/params : session (Any) - session RPC portant mcp_servers et http().
    @return : tuple - (schémas OpenAI des outils MCP, registre nom_sanitizé -> (MCPClient, nom_original)).
    """
    servers = getattr(session, "mcp_servers", None) or []
    if not servers or not hasattr(session, "http"):
        return ([], {})

    openai_tools: List[Dict[str, Any]] = []
    registry: Dict[str, tuple[Any, str]] = {}
    for sidx, srv in enumerate(servers):
        if not isinstance(srv, dict):
            continue
        url = srv.get("url")
        if not isinstance(url, str) or not url:
            continue
        srv_label = re.sub(
            r"[^a-zA-Z0-9_-]+", "_", str(srv.get("name") or f"srv{sidx}")
        ).strip("_") or f"srv{sidx}"
        try:
            mcp_client = taskbridge.MCPClient(session, url)
            await mcp_client.initialize()
            listed = await mcp_client.list_tools()
        except Exception:
            continue
        for t in listed:
            orig_name = str(t.get("name") or "").strip()
            if not orig_name:
                continue
            safe_tool = re.sub(r"[^a-zA-Z0-9_-]+", "_", orig_name).strip("_") or "tool"
            fn_name = f"mcp__{srv_label}__{safe_tool}"[:64]
            suffix = 2
            base_fn = fn_name
            while fn_name in registry:
                tail = f"_{suffix}"
                fn_name = f"{base_fn[: 64 - len(tail)]}{tail}"
                suffix += 1
            schema = t.get("inputSchema")
            if not isinstance(schema, dict) or schema.get("type") != "object":
                schema = {"type": "object", "properties": {}}
            openai_tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": fn_name,
                        "description": str(t.get("description") or f"MCP tool {orig_name} on {srv_label}"),
                        "parameters": schema,
                    },
                }
            )
            registry[fn_name] = (mcp_client, orig_name)
    return (openai_tools, registry)


def _resolve_max_context_chars() -> int:
    """
    @definition : Calcule le plafond de caractères du contexte depuis PLE_MAX_CONTEXT_CHARS ou COMPACT_AT_TOKENS.
    @args/params : Aucun (variables d'environnement).
    @return : int - nombre maximal de caractères conservés avant compaction.
    """
    env_chars = os.environ.get("PLE_MAX_CONTEXT_CHARS")
    if env_chars:
        return max(10000, int(env_chars))
    compact_tokens = os.environ.get("COMPACT_AT_TOKENS")
    if compact_tokens:
        # Conversion prudente (~4 caractères/token) si COMPACT_AT_TOKENS est fourni via submission.yaml
        return max(20000, int(compact_tokens) * 4)
    return 65000


async def _forward_usage(session: Any, model: str, resp: Any) -> None:
    """
    @definition : Transmet la consommation de tokens à l'évaluateur taskbridge si disponible.
    @args/params : session (Any), model (str), resp (Any) - réponse OpenAI.
    @return : None.
    """
    if not hasattr(session, "usage"):
        return
    usage = getattr(resp, "usage", None)
    if usage is None:
        return
    in_tok = int(getattr(usage, "prompt_tokens", 0) or 0)
    out_tok = int(getattr(usage, "completion_tokens", 0) or 0)
    try:
        await session.usage(model=model, input_tokens=in_tok, output_tokens=out_tok)
    except Exception:
        pass


def _is_session_stopping(session: Any) -> bool:
    """
    @definition : Détecte si la session taskbridge est annulée ou proche de son échéance.
    @args/params : session (Any) - session RPC éventuelle.
    @return : bool - True si la boucle doit se clôturer proprement.
    """
    cancelled_ev = getattr(session, "cancelled", None)
    if cancelled_ev is not None and hasattr(cancelled_ev, "is_set") and cancelled_ev.is_set():
        return True
    if hasattr(session, "time_left"):
        try:
            remaining = session.time_left()
            if remaining is not None and remaining <= 30:
                return True
        except Exception:
            pass
    return False


async def run_tool(
    session: Any,
    name: str,
    raw_arguments: str,
    work_dir: Optional[Path] = None,
    image_sink: Optional[List[Dict[str, Any]]] = None,
    mcp_registry: Optional[Dict[str, tuple[Any, str]]] = None,
) -> str:
    """
    Exécute un outil (natif taskbridge, MCP distant ou src/tools.py) et retourne toujours une chaîne,
    préfixée par 'Tool error:' en cas d'exception ou d'arguments invalides.
    """
    try:
        args = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
        if not isinstance(args, dict):
            return "Tool error: arguments must be a JSON object."
    except Exception as exc:
        return f"Tool error: invalid JSON arguments ({exc})."

    base_dir = Path(work_dir) if work_dir else Path(getattr(session, "workdir", None) or os.getcwd())
    is_remote = (not base_dir.exists()) and hasattr(session, "exec")

    # 0. Outils MCP découverts dynamiquement sur la session taskbridge
    if mcp_registry and name in mcp_registry:
        mcp_client, orig_name = mcp_registry[name]
        try:
            res = await mcp_client.call_tool(orig_name, args)
            return json.dumps(res, ensure_ascii=False)[:30000]
        except Exception as exc:
            return f"Tool error: MCP '{orig_name}' failed ({exc})"

    # 0b. Outil shell bash (routé vers session.exec en mode 2-conteneurs)
    if name == "bash":
        command = args.get("command")
        if not command or not isinstance(command, str):
            return "Tool error: 'command' is required."
        timeout_sec = int(args.get("timeout_sec", 120) or 120)
        try:
            if hasattr(session, "exec"):
                res = await session.exec(command, timeout_sec=timeout_sec)
                return json.dumps(res, ensure_ascii=False)[:30000]
            proc = subprocess.run(
                ["bash", "-c", command],
                cwd=str(base_dir) if base_dir.exists() else None,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            combined = (proc.stdout or "") + (proc.stderr or "")
            return json.dumps(
                {"exit_code": proc.returncode, "output": combined[:25000], "timed_out": False},
                ensure_ascii=False,
            )
        except Exception as exc:
            return f"Tool error: {exc}"

    # 1. Outils natifs du protocole taskbridge (read_file / write_file)
    if name == "read_file":
        rel_path = args.get("path")
        if not rel_path:
            return "Tool error: 'path' is required."
        try:
            target = _resolve_path(rel_path, base_dir)
            suffix = Path(rel_path).suffix.lower()
            if suffix in IMAGE_EXTENSIONS:
                if target.is_file():
                    img_res = inspect_image(str(target))
                    if img_res.get("__ple_image__") is True:
                        return _format_image_tool_summary(img_res, image_sink)
                    return json.dumps(img_res, ensure_ascii=False)
                if hasattr(session, "read_file"):
                    res = await session.read_file(rel_path)
                    raw_bytes: Optional[bytes] = None
                    if isinstance(res, bytes):
                        raw_bytes = res
                    elif isinstance(res, dict) and "content_b64" in res:
                        raw_bytes = base64.b64decode(res["content_b64"])
                    if raw_bytes is not None:
                        tmp_path: Optional[Path] = None
                        try:
                            with tempfile.NamedTemporaryFile(
                                suffix=suffix, delete=False
                            ) as tmp_f:
                                tmp_f.write(raw_bytes)
                                tmp_path = Path(tmp_f.name)
                            img_res = inspect_image(str(tmp_path))
                            if img_res.get("__ple_image__") is True:
                                img_res["file_name"] = Path(rel_path).name
                                img_res["file_path"] = rel_path
                                return _format_image_tool_summary(img_res, image_sink)
                            return json.dumps(img_res, ensure_ascii=False)
                        finally:
                            if tmp_path is not None and tmp_path.exists():
                                tmp_path.unlink(missing_ok=True)
            if hasattr(session, "read_file"):
                res = await session.read_file(rel_path)
                if isinstance(res, bytes):
                    return res.decode("utf-8", errors="replace")
                if isinstance(res, dict) and "content_b64" in res:
                    return base64.b64decode(res["content_b64"]).decode("utf-8", errors="replace")
                return str(res)
            return target.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            return f"Tool error: {exc}"

    if name == "write_file":
        rel_path = args.get("path")
        content = args.get("content", "")
        if not rel_path:
            return "Tool error: 'path' is required."
        try:
            if hasattr(session, "write_file"):
                text_data = content if isinstance(content, str) else content.decode("utf-8")
                written = await session.write_file(rel_path, text_data)
                size = written if isinstance(written, int) else len(text_data.encode("utf-8"))
                return f"Wrote {rel_path} ({size} bytes)."
            target = _resolve_path(rel_path, base_dir)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return f"Wrote {rel_path}."
        except Exception as exc:
            return f"Tool error: {exc}"

    # 2. Routage distant 2-conteneurs lorsque le workspace n'existe pas localement
    if is_remote:
        try:
            if name == "list_workspace_files":
                rel_base = str(args.get("base_dir", ".") or ".")
                cmd = f"find {shlex.quote(rel_base)} -maxdepth 4 -type f 2>/dev/null | sort | head -n 500"
                res = await session.exec(cmd, timeout_sec=60)
                files = [
                    line.lstrip("./") if line.startswith("./") else line
                    for line in (res.get("output") or "").splitlines()
                    if line.strip()
                ]
                return json.dumps(files, ensure_ascii=False)[:12000]
            if name == "read_workspace_file":
                rel_p = args.get("file_path") or args.get("path")
                if not rel_p or not hasattr(session, "read_file"):
                    return "Tool error: 'file_path' is required."
                raw_bytes = await session.read_file(rel_p)
                if isinstance(raw_bytes, dict) and "content_b64" in raw_bytes:
                    raw_bytes = base64.b64decode(raw_bytes["content_b64"])
                suffix = Path(rel_p).suffix.lower()
                if suffix in IMAGE_EXTENSIONS:
                    tmp_path = None
                    try:
                        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_f:
                            tmp_f.write(raw_bytes)
                            tmp_path = Path(tmp_f.name)
                        img_res = inspect_image(str(tmp_path))
                        if img_res.get("__ple_image__") is True:
                            img_res["file_name"] = Path(rel_p).name
                            img_res["file_path"] = rel_p
                            return _format_image_tool_summary(img_res, image_sink)
                        return json.dumps(img_res, ensure_ascii=False)
                    finally:
                        if tmp_path is not None:
                            tmp_path.unlink(missing_ok=True)
                text = raw_bytes.decode("utf-8", errors="replace") if isinstance(raw_bytes, bytes) else str(raw_bytes)
                max_lines = args.get("max_lines")
                if isinstance(max_lines, int) and max_lines > 0:
                    text = "\n".join(text.splitlines()[:max_lines])
                return text[:12000]
            if name == "write_workspace_file":
                rel_p = args.get("file_path") or args.get("path")
                content = args.get("content", "")
                if not rel_p or not hasattr(session, "write_file"):
                    return "Tool error: 'file_path' is required."
                written = await session.write_file(rel_p, content)
                return f"Wrote {rel_p} ({written} bytes)."
            if name == "execute_python_code":
                code = args.get("code", "")
                if not isinstance(code, str) or not code:
                    return "Tool error: 'code' is required."
                timeout_sec = int(args.get("timeout_seconds", 120) or 120)
                b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
                if len(b64) <= 32000:
                    cmd = (
                        "python3 -c \"import base64; "
                        f"exec(compile(base64.b64decode('{b64}').decode('utf-8'), '<agent>', 'exec'))\""
                    )
                    res = await session.exec(cmd, timeout_sec=timeout_sec)
                else:
                    tmp_remote = f"/tmp/_ple_run_{uuid.uuid4().hex[:12]}.py"
                    await session.write_file(tmp_remote, code)
                    res = await session.exec(
                        f"python3 {shlex.quote(tmp_remote)}; rc=$?; rm -f {shlex.quote(tmp_remote)}; exit $rc",
                        timeout_sec=timeout_sec,
                    )
                return json.dumps(
                    {
                        "exit_code": res.get("exit_code", 0),
                        "output": str(res.get("output") or "")[:12000],
                        "timed_out": bool(res.get("timed_out", False)),
                    },
                    ensure_ascii=False,
                )
            if name in {"extract_pdf_cascade", "inspect_image"} and hasattr(session, "read_file"):
                rel_p = args.get("file_path") or args.get("path")
                if not rel_p:
                    return "Tool error: 'file_path' is required."
                raw_bytes = await session.read_file(rel_p)
                if isinstance(raw_bytes, dict) and "content_b64" in raw_bytes:
                    raw_bytes = base64.b64decode(raw_bytes["content_b64"])
                suffix = Path(rel_p).suffix.lower() or (".pdf" if name == "extract_pdf_cascade" else ".png")
                tmp_path = None
                try:
                    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp_f:
                        tmp_f.write(raw_bytes)
                        tmp_path = Path(tmp_f.name)
                    local_args = dict(args)
                    local_args["file_path"] = str(tmp_path)
                    func_remote = TOOL_FUNCTIONS[name]
                    sig = inspect.signature(func_remote)
                    valid_args = {k: v for k, v in local_args.items() if k in sig.parameters}
                    res = func_remote(**valid_args)
                    if isinstance(res, dict) and res.get("__ple_image__") is True:
                        res["file_name"] = Path(rel_p).name
                        res["file_path"] = rel_p
                        return _format_image_tool_summary(res, image_sink)
                    return json.dumps(res, ensure_ascii=False)[:12000]
                finally:
                    if tmp_path is not None:
                        tmp_path.unlink(missing_ok=True)
        except Exception as exc:
            return f"Tool error: {exc}"

    # 3. Outils spécialisés de src/tools.py (mode local)
    func = TOOL_FUNCTIONS.get(name)
    if func is None:
        return f"Tool error: unknown tool '{name}'."

    if "file_path" in args and isinstance(args["file_path"], str):
        args["file_path"] = str(_resolve_path(args["file_path"], base_dir))
    if name == "list_workspace_files":
        args["base_dir"] = str(_resolve_path(args.get("base_dir", "."), base_dir))

    prev_cwd = os.getcwd()
    try:
        if base_dir.exists():
            os.chdir(base_dir)
        sig = inspect.signature(func)
        valid_args = {k: v for k, v in args.items() if k in sig.parameters}
        result = func(**valid_args)
    except Exception as exc:
        return f"Tool error: {exc}"
    finally:
        if Path(prev_cwd).exists():
            os.chdir(prev_cwd)

    if isinstance(result, dict) and result.get("__ple_image__") is True:
        return _format_image_tool_summary(result, image_sink)
    if isinstance(result, str):
        return result[:12000]
    return json.dumps(result, ensure_ascii=False)[:12000]


async def run_agent(
    session: Any,
    client: Any,
    model: str,
    max_turns: int = 120,
    max_output_tokens: int = 8192,
) -> str:
    """Boucle d'exécution principale compatible avec taskbridge et les tests synthétiques."""
    if hasattr(session, "time_left"):
        remaining = session.time_left()
        if remaining is not None and remaining <= 0:
            raise AgentError("Execution deadline expired before start.")

    raw_workdir = getattr(session, "workdir", None) or os.getcwd()
    work_dir = Path(raw_workdir)
    local_exists = work_dir.exists()

    instruction = (
        getattr(session, "instruction", None)
        or getattr(session, "prompt", None)
        or ""
    )

    # Initialisation de l'architecture hybride PLE (Couches 1 à 5)
    config = PLEHarnessConfig(work_dir=work_dir)
    if not local_exists:
        # Cas d'une session RPC distante pure (sans système de fichiers local partagé)
        tmp_scratch = Path(tempfile.mkdtemp(prefix="ple_scratch_"))
        config.SCRATCH_DIR = tmp_scratch

    config.SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    # Mémoire de travail intra-tâche isolée par workspace
    memory = WorkingMemory(work_dir)
    memory.load()
    indexer = DocumentMetadataIndexer(config.ENVIRONMENT_DIR)
    project_index = indexer.build_index() if local_exists else {"total_files": 0, "files": []}
    initial_files = {f["rel_path"] for f in project_index.get("files", [])}

    verifier = HardConstraintGateVerifier(config.SCRATCH_DIR)
    packager = DeliverablePackager(config.OUTPUT_DIR, initial_files)
    hooks = build_default_hooks(packager, verifier, config.SCRATCH_DIR)
    max_context_chars = int(os.environ.get("PLE_MAX_CONTEXT_CHARS", "65000"))

    resolved_str = str(work_dir.resolve()) if local_exists else str(work_dir)
    rel_paths = [f["rel_path"] for f in project_index.get("files", [])]
    domain_hint = getattr(session, "domain", None) or os.environ.get("PLE_DOMAIN")

    # Sélection automatique de la skill d'ingénierie selon la discipline détectée
    routed = build_phase2_system_prompt(
        base_prompt=SYSTEM_PROMPT,
        instruction=instruction,
        file_paths=rel_paths,
        domain_hint=domain_hint,
    )
    enriched_system_prompt = f"""{routed['system_prompt']}

--- ENVIRONNEMENT ET CARTOGRAPHIE (Couche 2) ---
Répertoire de travail : {resolved_str}
Discipline détectée : {routed['discipline']} ({routed['skill_name']})
Inventaire des fichiers locaux :
{json.dumps(project_index, indent=2)}

--- PROTOCOLE DE VALIDATION (Couches 4 & 5) ---
Avant de conclure, assure-toi que tous les livrables demandés ont été générés et validés."""

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": enriched_system_prompt},
        {"role": "user", "content": instruction},
    ]

    tools_schema = get_openai_tools_schema()
    start_time = time.time()
    max_duration = config.MAX_EXECUTION_TIME_SEC - 600
    deliverable_rejections = 0

    for turn in range(max_turns):
        if turn in (7, 13):  # Tours 8 et 14 (0-indexed)
            _sub_files = list((Path(session.workdir) / "submission").glob("*")) if (Path(session.workdir) / "submission").is_dir() else []
            if not any(f.is_file() and f.stat().st_size > 50 for f in _sub_files):
                messages.append({
                    "role": "user",
                    "content": (
                        f"[MILESTONE PACING CHECK - Turn {turn + 1}]: Stop exploratory snippets now. "
                        "Write and run a complete Python script that solves all constraints and generates the required deliverable file(s) on disk immediately, so you have time to run deterministic verification and refine."
                    ),
                })
        if hasattr(session, "time_left"):
            remaining = session.time_left()
            if remaining is not None and remaining <= 0:
                raise AgentError("Execution deadline exceeded.")
        if (time.time() - start_time) >= max_duration:
            raise AgentError("Maximum execution time budget exceeded.")

        if len(messages) > 28:
            messages = (
                messages[:2]
                + [
                    {
                        "role": "user",
                        "content": "[NOTE SYSTÈME] Historique compacté. Poursuis à partir des fichiers de l'espace de travail.",
                    }
                ]
                + messages[-22:]
            )

        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools_schema,
            tool_choice="auto",
            max_tokens=max_output_tokens,
        )
        choice = response.choices[0]
        msg = choice.message
        finish_reason = getattr(choice, "finish_reason", "stop")

        tool_calls = getattr(msg, "tool_calls", None)
        content = getattr(msg, "content", None)

        assistant_record: Dict[str, Any] = {"role": "assistant"}
        if content is not None:
            assistant_record["content"] = content
        if tool_calls:
            # Normalisation des appels d'outils (objets OpenAI ou dicts scriptés)
            assistant_record["tool_calls"] = [
                tc if isinstance(tc, dict) else (
                    tc.model_dump() if hasattr(tc, "model_dump") else {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                )
                for tc in tool_calls
            ]
        messages.append(assistant_record)

        if tool_calls:
            for tc in tool_calls:
                tc_id = tc["id"] if isinstance(tc, dict) else tc.id
                tc_func = tc["function"] if isinstance(tc, dict) else tc.function
                tc_name = tc_func["name"] if isinstance(tc_func, dict) else tc_func.name
                tc_args = (
                    tc_func["arguments"] if isinstance(tc_func, dict) else tc_func.arguments
                )
                tool_output = await run_tool(
                    session,
                    tc_name,
                    tc_args,
                    work_dir=work_dir,
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc_id,
                        "content": tool_output,
                    }
                )
            continue

        # Validation stricte de la réponse finale (exigée par test_harness.py)
        if finish_reason not in ("stop", None):
            raise AgentError(f"Unexpected finish_reason: {finish_reason}")
        if not content or not str(content).strip():
            raise AgentError("Empty final response from model.")

        # Vérification locale des livrables et de la porte G = 1 si le dossier local existe
        if local_exists and config.STRICT_SAFETY_GATE_G:
            audit = packager.validate_deliverables()
            if not audit["all_valid"] and deliverable_rejections < 2:
                deliverable_rejections += 1
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "[BLOCAGE LIVRABLES] Aucun nouveau fichier livrable non vide détecté. "
                            "Génère les fichiers demandés avant de conclure."
                        ),
                    }
                )
                continue

            gate_report = config.SCRATCH_DIR / "gate_report.json"
            if gate_report.exists():
                gate = verifier.verify_hard_constraints()
                if not gate["passed"]:
                    messages.append(
                        {
                            "role": "user",
                            "content": f"[BLOCAGE SÉCURITÉ G=0] {gate['reason']} Corrige avant de conclure.",
                        }
                    )
                    continue

        return str(content)

    raise AgentError(f"Agent exceeded turn limit ({max_turns}).")


EXPLORATION_TOOL_NAMES = {
    "bash",
    "read_file",
    "list_workspace_files",
    "read_workspace_file",
    "inspect_excel_file",
    "read_excel_sheet",
    "inspect_pdf_file",
    "read_pdf_pages",
    "search_pdf_text",
    "extract_pdf_cascade",
    "inspect_image",
}


def _estimate_messages_chars(messages: List[Dict[str, Any]]) -> int:
    """
    @definition : Estime la taille totale en caractères d'un historique de messages OpenAI.
    @args/params : messages (List[Dict[str, Any]]) - liste des messages de la session.
    @return : int - nombre approximatif de caractères cumulés (coût fixe pour image_url).
    """
    total = 0
    for msg in messages:
        content = msg.get("content")
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    if part.get("type") == "image_url":
                        total += 1600
                    else:
                        total += len(str(part.get("text") or ""))
                else:
                    total += len(str(part))
        elif content is not None:
            total += len(str(content))
        t_calls = msg.get("tool_calls")
        if t_calls:
            try:
                total += len(json.dumps(t_calls, ensure_ascii=False))
            except (TypeError, ValueError):
                total += len(str(t_calls))
    return total


def _replace_image_parts_with_placeholder(content: Any) -> Any:
    """
    @definition : Remplace les blocs image_url d'un contenu multimodal par un marqueur texte court.
    @args/params : content (Any) contenu d'un message OpenAI (str ou list).
    @return : Any contenu sans image base64.
    """
    if not isinstance(content, list):
        return content
    new_parts: List[Any] = []
    for part in content:
        if isinstance(part, dict) and part.get("type") == "image_url":
            new_parts.append({"type": "text", "text": "[image précédente compactée]"})
        else:
            new_parts.append(part)
    return new_parts


def _strip_old_images(
    messages: List[Dict[str, Any]], max_active_images: int = 3
) -> List[Dict[str, Any]]:
    """
    @definition : Conserve au plus max_active_images blocs image_url récents et compacte les plus anciens.
    @args/params : messages (List[Dict[str, Any]]), max_active_images (int).
    @return : List[Dict[str, Any]] historique avec images anciennes remplacées.
    """
    seen = 0
    out: List[Optional[Dict[str, Any]]] = [None] * len(messages)
    for idx in range(len(messages) - 1, -1, -1):
        msg = messages[idx]
        content = msg.get("content")
        if not isinstance(content, list):
            out[idx] = msg
            continue
        new_parts: List[Any] = [None] * len(content)
        modified = False
        for p_idx in range(len(content) - 1, -1, -1):
            part = content[p_idx]
            if isinstance(part, dict) and part.get("type") == "image_url":
                seen += 1
                if seen <= max_active_images:
                    new_parts[p_idx] = part
                else:
                    new_parts[p_idx] = {
                        "type": "text",
                        "text": "[image précédente compactée]",
                    }
                    modified = True
            else:
                new_parts[p_idx] = part
        if modified:
            copied = dict(msg)
            copied["content"] = new_parts
            out[idx] = copied
        else:
            out[idx] = msg
    return [m for m in out if m is not None]


def _compact_messages(
    messages: List[Dict[str, Any]],
    max_chars: int = 65000,
    keep_recent: int = 12,
    older_tool_limit: int = 350,
    max_active_images: int = 3,
) -> List[Dict[str, Any]]:
    """
    @definition : Compacte de façon déterministe les anciens retours d'outils et anciennes images.
    @args/params : messages, max_chars, keep_recent, older_tool_limit, max_active_images.
    @return : List[Dict[str, Any]] - historique borné sous max_chars autant que possible.
    """
    stripped = _strip_old_images(messages, max_active_images=max_active_images)
    if len(stripped) <= 2 or _estimate_messages_chars(stripped) <= max_chars:
        return list(stripped)

    prefix = list(stripped[:2])
    split_idx = max(2, len(stripped) - keep_recent)
    # Ne jamais couper au milieu d'une séquence assistant(tool_calls) -> tool
    while split_idx > 2 and stripped[split_idx].get("role") == "tool":
        split_idx -= 1

    older: List[Dict[str, Any]] = []
    for msg in stripped[2:split_idx]:
        copied = dict(msg)
        if isinstance(copied.get("content"), list):
            copied["content"] = _replace_image_parts_with_placeholder(
                copied["content"]
            )
        elif copied.get("role") == "tool":
            raw_text = str(copied.get("content") or "")
            if len(raw_text) > older_tool_limit:
                head = raw_text[:older_tool_limit]
                audit_lines = [
                    line
                    for line in raw_text.splitlines()
                    if "[HOOK_AUDIT]" in line and line not in head
                ]
                compact_text = f"{head}\n...[compacted older tool output]..."
                if audit_lines:
                    compact_text = f"{compact_text}\n" + "\n".join(audit_lines)
                copied["content"] = compact_text
        older.append(copied)

    tail = older + list(stripped[split_idx:])
    if _estimate_messages_chars(prefix + tail) <= max_chars:
        return prefix + tail

    # Passe 2 : supprimer les groupes complets les plus anciens tout en gardant >= 4 messages récents
    marker_text = (
        "[CONTEXT_COMPACTED] Anciens échanges outils compactés ; "
        "consulte .ple_scratch/working_memory.json pour l'état consolidé."
    )
    dropped_any = False
    while tail and len(tail) > 4 and _estimate_messages_chars(prefix + tail) > max_chars:
        first = tail.pop(0)
        if first.get("role") == "assistant" and first.get("tool_calls"):
            while tail and len(tail) > 4 and tail[0].get("role") == "tool":
                tail.pop(0)
        # Nettoyer tout message tool orphelin éventuel en tête de queue
        while tail and len(tail) > 4 and tail[0].get("role") == "tool":
            tail.pop(0)
        first_c = first.get("content")
        if isinstance(first_c, str) and first_c.startswith("[CONTEXT_COMPACTED]"):
            continue
        dropped_any = True

    if dropped_any or any(
        isinstance(m.get("content"), str)
        and m.get("content", "").startswith("[CONTEXT_COMPACTED]")
        for m in tail
    ):
        # Éviter d'empiler plusieurs marqueurs consécutifs
        tail = [
            m
            for m in tail
            if not (
                isinstance(m.get("content"), str)
                and m.get("content", "").startswith("[CONTEXT_COMPACTED]")
            )
        ]
        # Garantir qu'aucun tool orphelin ne précède le marqueur
        while tail and tail[0].get("role") == "tool":
            tail.pop(0)
        return prefix + [{"role": "user", "content": marker_text}] + tail

    return prefix + tail


def _is_daily_quota_error(err_text: str) -> bool:
    """
    @definition : Détecte un épuisement de quota journalier (429 PerDay ou retryDelay > 300 s).
    @args/params : err_text (str) - message d'exception (insensible à la casse).
    @return : bool - True si le retry immédiat est inutile, sinon False.
    """
    err_low = err_text.lower()
    daily_tokens = (
        "per day",
        "requestsperday",
        "daily limit",
        "daily quota",
    )
    if any(tok in err_low for tok in daily_tokens):
        return True
    if re.search(r"retry in \d+h", err_low):
        return True
    delay_match = re.search(
        r"retrydelay['\"]?\s*[:=]\s*['\"]?(\d+(?:\.\d+)?)s", err_low
    ) or re.search(r"retry in (\d+(?:\.\d+)?)s", err_low)
    if delay_match and float(delay_match.group(1)) > 300.0:
        return True
    return False


async def _create_completion_with_compaction(
    client: Any,
    messages: List[Dict[str, Any]],
    max_chars: int = 65000,
    max_transient_retries: int = 3,
    **kwargs: Any,
) -> Any:
    """
    @definition : Appelle chat.completions.create avec compaction et retry sur 400 contexte / 503 transitoire.
    @args/params : client, messages, max_chars, max_transient_retries, **kwargs.
    @return : Any - réponse du client OpenAI.
    """
    messages[:] = _compact_messages(messages, max_chars=max_chars)
    backoff_delays = (2.0, 5.0, 10.0)
    for attempt in range(max_transient_retries + 1):
        try:
            return await client.chat.completions.create(messages=messages, **kwargs)
        except Exception as exc:
            err_low = str(exc).lower()
            if any(
                tok in err_low
                for tok in ("context length", "too long", "maximum context")
            ):
                # Compaction agressive de secours sur 400 / dépassement de contexte
                messages[:] = _compact_messages(
                    messages,
                    max_chars=max(2000, max_chars // 2),
                    keep_recent=6,
                    older_tool_limit=180,
                )
                return await client.chat.completions.create(messages=messages, **kwargs)
            is_rate_limit = any(
                tok in err_low
                for tok in ("429", "resource_exhausted", "rate limit", "ratelimit")
            )
            # Échec immédiat sur quota journalier épuisé (évite d'attendre plusieurs minutes pour rien)
            if is_rate_limit and _is_daily_quota_error(err_low):
                raise
            is_transient = any(
                tok in err_low
                for tok in ("503", "unavailable", "high demand", "overloaded")
            )
            if (is_rate_limit or is_transient) and attempt < max_transient_retries:
                if is_rate_limit:
                    match = re.search(r"retry in (\d+(?:\.\d+)?)s", err_low)
                    delay = min(90.0, float(match.group(1)) + 2.0) if match else 50.0
                else:
                    delay = backoff_delays[min(attempt, len(backoff_delays) - 1)]
                await asyncio.sleep(delay)
                continue
            raise


def _record_gate_rejection(
    memory: WorkingMemory,
    phase2_calls: int,
    action: str,
    reason: str,
    consecutive_rejections: int,
    max_rejections: int,
    p2_messages: List[Dict[str, Any]],
    prompt_text: str,
) -> int:
    """
    @definition : Enregistre un rejet de gate local et lève AgentError au-delà du plafond.
    @args/params : memory, phase2_calls, action, reason, consecutive_rejections, max_rejections, p2_messages, prompt_text.
    @return : int - nouveau compteur de rejets consécutifs.
    """
    memory.record_attempt(phase2_calls, action, "REJECTED", reason)
    memory.save()
    updated_count = consecutive_rejections + 1
    if updated_count >= max_rejections:
        raise AgentError(
            f"Gate rejected {updated_count} consecutive times without tool recovery: {reason}"
        )
    p2_messages.append({"role": "user", "content": prompt_text})
    return updated_count


async def run_bi_model_agent(
    session: Any,
    client: Any,
    exploration_model: str = "gemini-3.8-flash",
    reasoning_model: Optional[str] = None,
    max_calls: int = 150,
    phase1_max_calls: int = 25,
    budget_sec: int = 3000,
    max_output_tokens: int = 8192,
    max_gate_rejections: int = 3,
) -> Dict[str, Any]:
    """
    @definition : exécute le harnais multi-phase (Phase 1 exploration -> Phase 2 optimisation + skill)
    @args/params : session, client, exploration_model, reasoning_model, max_calls, phase1_max_calls, budget_sec, max_output_tokens, max_gate_rejections
    @return : Dict[str, Any] bilan {'final_message', 'discipline', 'skill_name', 'phase1_calls', 'phase2_calls'}
    """
    # Conformité AGENTS.md : par défaut, les deux phases utilisent le même modèle unique
    effective_reasoning_model = reasoning_model or exploration_model
    # initialisation du workspace et de l'index documentaire
    start_time = time.time()
    raw_workdir = getattr(session, "workdir", None) or os.getcwd()
    work_dir = Path(raw_workdir)
    local_exists = work_dir.exists()
    instruction = (
        getattr(session, "instruction", None)
        or getattr(session, "prompt", None)
        or ""
    )

    config = PLEHarnessConfig(work_dir=work_dir)
    if not local_exists:
        config.SCRATCH_DIR = Path(tempfile.mkdtemp(prefix="ple_scratch_"))
    config.SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    # Mémoire de travail isolée (dans /tmp si conteneur serve en lecture seule)
    memory = WorkingMemory(work_dir if local_exists else config.SCRATCH_DIR)
    memory.load()

    indexer = DocumentMetadataIndexer(config.ENVIRONMENT_DIR)
    project_index = (
        indexer.build_index() if local_exists else {"total_files": 0, "files": []}
    )
    if not local_exists and hasattr(session, "exec"):
        # Découverte distante des fichiers du conteneur tâche (mode 2-conteneurs)
        try:
            find_res = await session.exec(
                "find . -maxdepth 4 -type f 2>/dev/null | sed 's|^\\./||' | sort | head -n 500",
                timeout_sec=60,
            )
            remote_paths = [
                ln.strip()
                for ln in (find_res.get("output") or "").splitlines()
                if ln.strip()
            ]
            project_index = {
                "total_files": len(remote_paths),
                "files": [{"rel_path": p} for p in remote_paths],
            }
        except Exception:
            pass
    initial_files = {f["rel_path"] for f in project_index.get("files", [])}
    rel_paths = [f["rel_path"] for f in project_index.get("files", [])]
    verifier = HardConstraintGateVerifier(config.SCRATCH_DIR)
    packager = DeliverablePackager(config.OUTPUT_DIR, initial_files)
    hooks = build_default_hooks(packager, verifier, config.SCRATCH_DIR)
    max_context_chars = _resolve_max_context_chars()

    mcp_tools, mcp_registry = await _discover_mcp_tools(session)
    all_tools = (get_openai_tools_schema() + mcp_tools)[:128]
    phase1_tools = (
        [t for t in get_openai_tools_schema() if t["function"]["name"] in EXPLORATION_TOOL_NAMES]
        + mcp_tools
    )[:128]

    # Précharger automatiquement docs/ifc_contract.md si présent et compact (<= 12 Ko)
    contract_preload = (
        _load_ifc_contract_snippet(work_dir, rel_paths) if local_exists else None
    )
    contract_block = ""
    if contract_preload is not None:
        rel_contract, contract_text = contract_preload
        memory.record_file(rel_contract)
        memory.save()
        contract_block = f"\n\n[CONTRAT IFC PRÉCHARGÉ : {rel_contract}]\n{contract_text}"
    templates_docs_block = (
        _build_templates_and_active_docs_block(work_dir, rel_paths)
        if local_exists
        else ""
    )
    if templates_docs_block:
        contract_block = f"{contract_block}{templates_docs_block}"
    p1_instruction = f"{instruction}{contract_block}"

    # Phase 1 : lecture initiale et extraction structurée par le modèle rapide
    p1_cap = max(1, min(phase1_max_calls, max_calls // 3))
    p1_messages: List[Dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                f"{EXPLORATION_SYSTEM_PROMPT}\n\n"
                f"Inventaire initial :\n{json.dumps(project_index, indent=2)}"
            ),
        },
        {"role": "user", "content": p1_instruction},
    ]

    # Précharger automatiquement les planches visuelles clés (A-101, A-301) si workspace image-only
    preload_paths = (
        _select_preload_images(rel_paths, max_images=2) if local_exists else []
    )
    preloaded_imgs: List[Dict[str, Any]] = []
    preloaded_rels: List[str] = []
    for rel_img in preload_paths:
        img_path = work_dir / rel_img
        if img_path.is_file():
            img_res = inspect_image(str(img_path), max_side_px=1400)
            if isinstance(img_res, dict) and img_res.get("__ple_image__") is True:
                preloaded_imgs.append(img_res)
                preloaded_rels.append(rel_img)
                memory.record_file(rel_img)
    if preloaded_imgs:
        memory.save()
        remaining_imgs = [
            p
            for p in rel_paths
            if Path(p).suffix.lower() in IMAGE_EXTENSIONS
            and p not in preloaded_rels
            and not any(
                tok in Path(p).name.lower() for tok in ("debug", "summary", "preview")
            )
            and not p.lower().startswith(("output/", "submission/"))
        ]
        extra_note = (
            "\n\n[IMAGES PRÉCHARGÉES PHASE 1] Planches jointes : "
            + ", ".join(preloaded_rels)
        )
        if remaining_imgs:
            extra_note += (
                ". Inspecte aussi les planches restantes via inspect_image : "
                + ", ".join(remaining_imgs)
            )
        multimodal_user = _build_multimodal_user_message(preloaded_imgs)
        parts = list(multimodal_user.get("content", []))
        p1_messages[1] = {
            "role": "user",
            "content": [{"type": "text", "text": f"{p1_instruction}{extra_note}"}]
            + parts[1:],
        }

    phase1_calls = 0
    exploration_summary = ""
    for _ in range(p1_cap):
        if _is_session_stopping(session):
            return {
                "final_message": getattr(session, "final_message", "") or exploration_summary or "Task stopped before completion.",
                "discipline": "general",
                "skill_name": "",
                "moe_experts": [],
                "phase1_calls": phase1_calls,
                "phase2_calls": 0,
            }
        if (time.time() - start_time) >= budget_sec:
            raise AgentError("Maximum execution time budget exceeded.")
        phase1_calls += 1
        resp = await _create_completion_with_compaction(
            client,
            p1_messages,
            max_chars=max_context_chars,
            model=exploration_model,
            tools=phase1_tools,
            tool_choice="auto",
            max_tokens=max_output_tokens,
        )
        await _forward_usage(session, exploration_model, resp)
        msg = resp.choices[0].message
        t_calls = getattr(msg, "tool_calls", None)
        content = getattr(msg, "content", None)

        rec: Dict[str, Any] = {"role": "assistant"}
        if content is not None:
            rec["content"] = content
        if t_calls:
            rec["tool_calls"] = [
                tc if isinstance(tc, dict) else (
                    tc.model_dump() if hasattr(tc, "model_dump") else {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                )
                for tc in t_calls
            ]
        p1_messages.append(rec)

        if t_calls:
            # Réinitialisation du compteur de rejets dès qu'un outil est appelé
            consecutive_gate_rejections = 0
            p1_images: List[Dict[str, Any]] = []
            for tc in t_calls:
                tc_id = tc["id"] if isinstance(tc, dict) else tc.id
                tc_fn = tc["function"] if isinstance(tc, dict) else tc.function
                tc_name = tc_fn["name"] if isinstance(tc_fn, dict) else tc_fn.name
                tc_args = (
                    tc_fn["arguments"] if isinstance(tc_fn, dict) else tc_fn.arguments
                )
                out = await run_tool(
                    session,
                    tc_name,
                    tc_args,
                    work_dir=work_dir,
                    image_sink=p1_images,
                    mcp_registry=mcp_registry,
                )
                # Enregistrement des fichiers inspectés en Phase 1 dans WorkingMemory
                try:
                    parsed_args = (
                        tc_args
                        if isinstance(tc_args, dict)
                        else json.loads(tc_args or "{}")
                    )
                    if isinstance(parsed_args, dict):
                        target_path = parsed_args.get("path") or parsed_args.get(
                            "file_path"
                        )
                        if isinstance(target_path, str):
                            memory.record_file(target_path)
                except (TypeError, ValueError, json.JSONDecodeError):
                    pass
                p1_messages.append(
                    {"role": "tool", "tool_call_id": tc_id, "content": out}
                )
            if p1_images:
                p1_messages.append(_build_multimodal_user_message(p1_images))
            continue

        exploration_summary = str(content or "").strip()
        break

    # Routage vers la skill d'ingénierie spécialisée pour la Phase 2
    domain_hint = getattr(session, "domain", None) or os.environ.get("PLE_DOMAIN")
    routed = build_phase2_system_prompt(
        base_prompt=REASONING_SYSTEM_PROMPT,
        instruction=instruction,
        file_paths=rel_paths,
        exploration_summary=exploration_summary,
        domain_hint=domain_hint,
    )
    # Persistance de l'état Phase 1 avant l'injection en Phase 2
    memory.set_fact("phase1_calls", phase1_calls)
    memory.set_fact("discipline", routed["discipline"])
    memory.set_fact("skill_name", routed["skill_name"])
    memory.set_fact("moe_experts", routed.get("moe_experts", []))
    memory.save()

    # Phase 2 : modélisation physique, optimisation et validation par le modèle fort
    p2_messages: List[Dict[str, Any]] = [
        {"role": "system", "content": routed["system_prompt"]},
        {
            "role": "user",
            "content": (
                f"Énoncé de la tâche :\n{instruction}{contract_block}\n\n"
                f"Synthèse structurée Phase 1 :\n{exploration_summary or '(aucune)'}\n\n"
                f"{memory.to_prompt_summary()}"
            ),
        },
    ]

    phase2_calls = 0
    consecutive_gate_rejections = 0
    last_non_empty_content = ""
    remaining_calls = max(1, max_calls - phase1_calls)
    for _ in range(remaining_calls):
        if _is_session_stopping(session):
            memory.set_fact("phase2_calls", phase2_calls)
            memory.save()
            return {
                "final_message": (
                    last_non_empty_content
                    or getattr(session, "final_message", "")
                    or exploration_summary
                    or "Task stopped before completion."
                ),
                "discipline": routed["discipline"],
                "skill_name": routed["skill_name"],
                "moe_experts": routed.get("moe_experts", []),
                "phase1_calls": phase1_calls,
                "phase2_calls": phase2_calls,
            }
        if (time.time() - start_time) >= budget_sec:
            raise AgentError("Maximum execution time budget exceeded.")
        phase2_calls += 1
        resp = await _create_completion_with_compaction(
            client,
            p2_messages,
            max_chars=max_context_chars,
            model=effective_reasoning_model,
            tools=all_tools,
            tool_choice="auto",
            max_tokens=max_output_tokens,
        )
        await _forward_usage(session, effective_reasoning_model, resp)
        choice = resp.choices[0]
        msg = choice.message
        t_calls = getattr(msg, "tool_calls", None)
        content = getattr(msg, "content", None)
        if content is not None and str(content).strip():
            last_non_empty_content = str(content).strip()

        rec = {"role": "assistant"}
        if content is not None and str(content).strip():
            rec["content"] = content
        elif not t_calls:
            # Conserver un contenu non vide pour les réponses thinking-only
            rec["content"] = "(thinking)"
        if t_calls:
            rec["tool_calls"] = [
                tc if isinstance(tc, dict) else (
                    tc.model_dump() if hasattr(tc, "model_dump") else {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                )
                for tc in t_calls
            ]
        p2_messages.append(rec)

        if t_calls:
            # Réinitialisation du compteur de rejets dès qu'un outil est appelé
            consecutive_gate_rejections = 0
            p2_images: List[Dict[str, Any]] = []
            for tc in t_calls:
                tc_id = tc["id"] if isinstance(tc, dict) else tc.id
                tc_fn = tc["function"] if isinstance(tc, dict) else tc.function
                tc_name = tc_fn["name"] if isinstance(tc_fn, dict) else tc_fn.name
                tc_args = (
                    tc_fn["arguments"] if isinstance(tc_fn, dict) else tc_fn.arguments
                )
                out = await run_tool(
                    session,
                    tc_name,
                    tc_args,
                    work_dir=work_dir,
                    image_sink=p2_images,
                    mcp_registry=mcp_registry,
                )
                # Hook post_tool : audit immédiat des livrables écrits sans attendre finish
                if local_exists and config.STRICT_SAFETY_GATE_G:
                    hook_note = hooks.run_post_tool(tc_name, tc_args, out, work_dir)
                    if hook_note:
                        out = f"{out}\n\n{hook_note}"
                p2_messages.append(
                    {"role": "tool", "tool_call_id": tc_id, "content": out}
                )
            if p2_images:
                p2_messages.append(_build_multimodal_user_message(p2_images))
            continue

        if not content or not str(content).strip():
            # Compacter l'historique avant relance pour éviter l'épuisement du budget thinking-only
            p2_messages[:] = _compact_messages(
                p2_messages,
                max_chars=max(20000, max_context_chars // 2),
                keep_recent=8,
                older_tool_limit=220,
            )
            consecutive_gate_rejections = _record_gate_rejection(
                memory=memory,
                phase2_calls=phase2_calls,
                action="empty_response",
                reason="Empty content / thinking-only response without tool call.",
                consecutive_rejections=consecutive_gate_rejections,
                max_rejections=max_gate_rejections,
                p2_messages=p2_messages,
                prompt_text=(
                    "[RÉPONSE VIDE / THINKING] Aucun appel d'outil ni réponse finale détecté. "
                    "Reste bref et appelle immédiatement un outil (execute_python_code ou write_file) "
                    "pour corriger le livrable en une étape ciblée."
                ),
            )
            continue

        # Hooks pre_finish : audit local des livrables et de la porte G = 1 avant acceptation
        if local_exists and config.STRICT_SAFETY_GATE_G:
            blockers = hooks.run_pre_finish()
            if blockers:
                blocker = blockers[0]
                prompt_text = blocker["prompt"]
                if consecutive_gate_rejections >= 1:
                    # Compacter l'historique et rappeler explicitement d'appeler un outil avant épuisement des rejets
                    p2_messages[:] = _compact_messages(
                        p2_messages,
                        max_chars=max(20000, max_context_chars // 2),
                        keep_recent=8,
                        older_tool_limit=220,
                    )
                    prompt_text = (
                        f"{prompt_text} [ACTION OUTIL OBLIGATOIRE] Tu viens de répondre sans appeler d'outil ; "
                        "appelle write_file ou execute_python_code au prochain tour sinon la session sera arrêtée."
                    )
                consecutive_gate_rejections = _record_gate_rejection(
                    memory=memory,
                    phase2_calls=phase2_calls,
                    action=blocker["action"],
                    reason=blocker["reason"],
                    consecutive_rejections=consecutive_gate_rejections,
                    max_rejections=max_gate_rejections,
                    p2_messages=p2_messages,
                    prompt_text=prompt_text,
                )
                continue

        memory.set_fact("phase2_calls", phase2_calls)
        memory.save()
        return {
            "final_message": str(content),
            "discipline": routed["discipline"],
            "skill_name": routed["skill_name"],
            "moe_experts": routed.get("moe_experts", []),
            "phase1_calls": phase1_calls,
            "phase2_calls": phase2_calls,
        }

    raise AgentError(f"Bi-model agent exceeded call budget ({max_calls}).")
