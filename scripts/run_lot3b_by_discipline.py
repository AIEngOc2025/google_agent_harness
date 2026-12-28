"""Incremental 4-day Lot 3B runner executing eval/run.py one discipline per day.

Partitions the 29 public PLE dev tasks from eval/dev_set.yaml into four
disciplines (lightest first: structural, mechanical, electrical, civil), runs
preflight guards (free disk space, frozen harness.tree, proxy reachability,
HF_TOKEN, Docker daemon), persists progress under gitignored runs/lot3b_state.json,
exports runs/lot3b_metrics.csv for figure regeneration, and supports --resume,
--regrade, --prune-docker, --status, and --dry-run.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from typing import Any, Dict, List, Optional, Tuple
import urllib.parse

import yaml


# Ordre d'exécution recommandé : du plus léger (aucune image MCP world) au plus lourd
DISCIPLINE_ORDER: List[Tuple[str, str]] = [
    ("structural", "Structural engineering"),
    ("mechanical", "Mechanical engineering"),
    ("electrical", "Electrical engineering"),
    ("civil", "Civil engineering"),
]
DISCIPLINE_MAP: Dict[str, str] = dict(DISCIPLINE_ORDER)

# Colonnes CSV compatibles avec scripts/generate_writeup_figures.py --metrics-csv
CSV_COLUMNS: List[str] = [
    "task_id",
    "discipline",
    "grading",
    "combined_score",
    "reward",
    "measured",
    "status",
    "seconds",
    "total_tokens",
    "input_tokens",
    "output_tokens",
    "run_dir",
]

# Seuils disque (en Gio)
DISK_WARN_GIB = 15.0
DISK_MIN_CHECKS_ONLY_GIB = 10.0
DISK_MIN_WITH_RUBRIC_GIB = 25.0

# Chemin uv par défaut sur ce poste avec repli sur PATH
DEFAULT_UV_BIN = "/Users/mpaga/.local/bin/uv"


def _utc_now_iso() -> str:
    """
    @definition : Retourne l'horodatage UTC courant au format ISO 8601.
    @args/params : Aucun.
    @return : Chaîne ISO 8601 UTC (ex. '2026-12-28T15:00:00Z').
    """
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_uv_bin() -> str:
    """
    @definition : Détermine le chemin exécutable du binaire uv.
    @args/params : Aucun.
    @return : Chemin absolu vers uv si trouvé, sinon 'uv'.
    """
    if Path(DEFAULT_UV_BIN).exists():
        return DEFAULT_UV_BIN
    return shutil.which("uv") or "uv"


def load_tasks_by_discipline(dev_set_path: Path) -> Dict[str, List[Dict[str, Any]]]:
    """
    @definition : Charge eval/dev_set.yaml et regroupe les 29 tâches par spécialité.
    @args/params : dev_set_path (Path) chemin vers eval/dev_set.yaml.
    @return : Dictionnaire ordonné {clé_discipline: [dicts de tâches]}.
    """
    # Lecture YAML stricte du catalogue public
    data = yaml.safe_load(dev_set_path.read_text(encoding="utf-8"))
    domain_to_key = {domain: key for key, domain in DISCIPLINE_ORDER}
    grouped: Dict[str, List[Dict[str, Any]]] = {key: [] for key, _ in DISCIPLINE_ORDER}

    for task in data.get("tasks", []):
        domain = str(task.get("domain", ""))
        key = domain_to_key.get(domain)
        if key is None:
            raise ValueError(f"Unknown discipline in {dev_set_path}: {domain!r}")
        grouped[key].append(dict(task))
    return grouped


def compute_current_harness_tree(repo_root: Path) -> Optional[str]:
    """
    @definition : Calcule le digest harness.tree courant du dépôt via kit.artifacts.
    @args/params : repo_root (Path) racine du dépôt.
    @return : Empreinte SHA-256 hexadécimale, ou None si indisponible.
    """
    # Insertion temporaire de la racine si le script est exécuté hors racine
    root_str = str(repo_root.resolve())
    inserted = False
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
        inserted = True
    try:
        from kit import artifacts as kit_artifacts

        entries = kit_artifacts.worktree_entries(repo_root)
        if entries is None:
            return None
        return kit_artifacts.harness_tree(entries)
    except Exception:
        return None
    finally:
        if inserted and root_str in sys.path:
            sys.path.remove(root_str)


def parse_env_file(env_file: Optional[Path]) -> Dict[str, str]:
    """
    @definition : Parse un fichier .env/local.env en dictionnaire sans jamais afficher ses valeurs.
    @args/params : env_file (Path|None) chemin du fichier env optionnel.
    @return : Dictionnaire {CLE: VALEUR} lu depuis le fichier (vide si absent).
    """
    values: Dict[str, str] = {}
    if env_file is None or not env_file.exists():
        return values

    # Extraction ligne à ligne des paires CLE=VALEUR hors commentaires
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, val = line.split("=", 1)
        cleaned_key = key.strip()
        cleaned_val = val.strip().strip('"').strip("'")
        if cleaned_key:
            values[cleaned_key] = cleaned_val
    return values


def _is_tcp_reachable(url: str, timeout_sec: float = 5.0) -> Tuple[bool, str]:
    """
    @definition : Vérifie qu'un endpoint HTTP(S) accepte une connexion TCP sans divulguer d'identifiants.
    @args/params : url (str) URL du proxy, timeout_sec (float) délai maximal en secondes.
    @return : Tuple (accessible: bool, cible_sans_secret: str).
    """
    try:
        parts = urllib.parse.urlsplit(url.strip())
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        if not host:
            return False, "invalid-url"
    except ValueError:
        return False, "invalid-url"

    target = f"{host}:{port}"
    try:
        with socket.create_connection((host, port), timeout=timeout_sec):
            return True, target
    except OSError:
        return False, target


def _check_docker_daemon() -> bool:
    """
    @definition : Vérifie que le daemon Docker local répond à 'docker info'.
    @args/params : Aucun.
    @return : True si Docker est joignable (code retour 0), sinon False.
    """
    try:
        proc = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return proc.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _read_manifest_harness_tree(repo_root: Path) -> Optional[str]:
    """
    @definition : Lit harness.tree dans artifacts/manifest.json s'il existe.
    @args/params : repo_root (Path) racine du dépôt.
    @return : Empreinte harness.tree (str) ou None si absente/illisible.
    """
    manifest_path = repo_root / "artifacts" / "manifest.json"
    if not manifest_path.exists():
        return None
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        harness = payload.get("harness")
        if isinstance(harness, dict) and isinstance(harness.get("tree"), str):
            return harness["tree"]
    except (OSError, ValueError):
        return None
    return None


def check_preflight(
    repo_root: Path,
    discipline: str,
    tasks: List[Dict[str, Any]],
    env_file: Optional[Path],
    state: Dict[str, Any],
    allow_tree_change: bool = False,
    force_low_disk: bool = False,
    current_tree: Optional[str] = None,
    free_gib_override: Optional[float] = None,
    docker_ok_override: Optional[bool] = None,
    proxy_ok_override: Optional[bool] = None,
) -> List[str]:
    """
    @definition : Exécute les contrôles pré-vol (disque, gel harness.tree, proxy, HF_TOKEN, Docker).
    @args/params : repo_root (Path), discipline (str), tasks (list), env_file (Path|None), state (dict), drapeaux d'outrepassement et injections de test.
    @return : Liste des erreurs bloquantes (vide si tout est conforme).
    """
    errors: List[str] = []
    warnings: List[str] = []

    # 1. Contrôle d'espace disque libre
    if free_gib_override is None:
        usage = shutil.disk_usage(repo_root)
        free_gib = usage.free / float(1024 ** 3)
    else:
        free_gib = free_gib_override

    has_rubric = any(t.get("grading") == "rubric" for t in tasks)
    min_disk = DISK_MIN_WITH_RUBRIC_GIB if has_rubric else DISK_MIN_CHECKS_ONLY_GIB
    if free_gib < DISK_WARN_GIB:
        warnings.append(f"Low free disk space: {free_gib:.1f} GiB free.")
    if free_gib < min_disk and not force_low_disk:
        mode = "rubric/MCP world" if has_rubric else "checks-only"
        errors.append(
            f"Disk space too low ({free_gib:.1f} GiB free < {min_disk:.0f} GiB required for {mode} discipline '{discipline}'). "
            "Free space or pass --force-low-disk."
        )

    # 2. Contrôle de gel harness.tree entre les 4 jours
    tree = current_tree if current_tree is not None else compute_current_harness_tree(repo_root)
    frozen_tree = state.get("frozen_harness_tree")
    manifest_tree = _read_manifest_harness_tree(repo_root)
    expected_tree = frozen_tree or manifest_tree
    if expected_tree and tree and tree != expected_tree and not allow_tree_change:
        errors.append(
            f"Harness tree drift detected: current={tree[:12]} != frozen={expected_tree[:12]}. "
            "Revert harness edits to keep 4-day artifacts consistent, or pass --allow-tree-change."
        )

    # 3. Contrôle de présence et joignabilité du proxy modèle (sans afficher aucun secret)
    file_env = parse_env_file(env_file)
    proxy_url = os.environ.get("MODEL_PROXY_URL") or file_env.get("MODEL_PROXY_URL", "")
    proxy_key = os.environ.get("MODEL_PROXY_KEY") or file_env.get("MODEL_PROXY_KEY", "")
    if not proxy_url:
        errors.append("MODEL_PROXY_URL is not set (export it or pass --env-file local.env).")
    if not proxy_key:
        errors.append("MODEL_PROXY_KEY is not set (export it or pass --env-file local.env).")
    if proxy_url:
        if proxy_ok_override is None:
            reachable, target = _is_tcp_reachable(proxy_url)
        else:
            reachable, target = proxy_ok_override, "configured-proxy"
        if not reachable:
            errors.append(
                f"MODEL_PROXY_URL endpoint is not reachable ({target}). "
                "Start kit/model_proxy/start.sh before running eval/run.py."
            )

    # 4. Contrôle de présence d'un jeton Hugging Face pour le téléchargement des tâches
    hf_token = (
        os.environ.get("HF_TOKEN")
        or file_env.get("HF_TOKEN")
        or os.environ.get("PLE_HF_TOKEN")
        or file_env.get("PLE_HF_TOKEN")
        or ""
    )
    hf_cache_token = Path.home() / ".cache" / "huggingface" / "token"
    if not hf_token and not hf_cache_token.exists():
        errors.append("HF_TOKEN is missing (set HF_TOKEN in env/--env-file or run 'uv run hf auth login').")

    # 5. Contrôle du daemon Docker
    docker_ok = docker_ok_override if docker_ok_override is not None else _check_docker_daemon()
    if not docker_ok:
        errors.append("Docker daemon is not reachable ('docker info' failed). Start Docker Desktop first.")

    for warn in warnings:
        print(f"[WARN] {warn}")
    return errors


def load_state(state_path: Path) -> Dict[str, Any]:
    """
    @definition : Charge l'état incrémental Lot 3B depuis runs/lot3b_state.json.
    @args/params : state_path (Path) chemin du fichier d'état JSON.
    @return : Dictionnaire d'état initialisé ou rechargé.
    """
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {
        "format": 1,
        "frozen_harness_tree": None,
        "updated_at": _utc_now_iso(),
        "disciplines": {},
        "tasks": {},
    }


def save_state(state_path: Path, state: Dict[str, Any]) -> None:
    """
    @definition : Sauvegarde atomiquement l'état incrémental Lot 3B au format JSON.
    @args/params : state_path (Path) chemin cible, state (dict) état à persister.
    @return : None
    """
    state["updated_at"] = _utc_now_iso()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = state_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp_path, state_path)


def select_tasks_to_run(
    discipline_tasks: List[Dict[str, Any]],
    state: Dict[str, Any],
    discipline: str,
    resume: bool = True,
) -> List[str]:
    """
    @definition : Sélectionne les identifiants de tâches à lancer pour une spécialité.
    @args/params : discipline_tasks (list), state (dict), discipline (str), resume (bool) pour ignorer celles déjà mesurées.
    @return : Liste ordonnée d'identifiants de tâches.
    """
    _ = discipline
    known_tasks = state.get("tasks", {})
    selected: List[str] = []
    for task in discipline_tasks:
        tid = str(task["id"])
        rec = known_tasks.get(tid)
        if resume and isinstance(rec, dict) and rec.get("measured") is True:
            continue
        selected.append(tid)
    return selected


def _extract_token_counts(tokens: Any) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """
    @definition : Extrait (total, input, output) depuis le champ tokens d'un résultat eval/run.py.
    @args/params : tokens (Any) dictionnaire tokens ou None.
    @return : Tuple (total_tokens, input_tokens, output_tokens).
    """
    if not isinstance(tokens, dict):
        return None, None, None
    in_tok = tokens.get("input", tokens.get("input_tokens"))
    out_tok = tokens.get("output", tokens.get("output_tokens"))
    tot_tok = tokens.get("total", tokens.get("total_tokens"))
    in_int = int(in_tok) if isinstance(in_tok, (int, float)) and not isinstance(in_tok, bool) else None
    out_int = int(out_tok) if isinstance(out_tok, (int, float)) and not isinstance(out_tok, bool) else None
    if isinstance(tot_tok, (int, float)) and not isinstance(tot_tok, bool):
        tot_int: Optional[int] = int(tot_tok)
    elif in_int is not None or out_int is not None:
        tot_int = (in_int or 0) + (out_int or 0)
    else:
        tot_int = None
    return tot_int, in_int, out_int


def ingest_run_results(
    state: Dict[str, Any],
    discipline: str,
    run_dir: Path,
    discipline_tasks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    @definition : Fusionne results.json d'un run eval/run.py dans l'état incrémental de la spécialité.
    @args/params : state (dict), discipline (str), run_dir (Path), discipline_tasks (list).
    @return : Dictionnaire d'état mis à jour.
    """
    results_path = run_dir / "results.json"
    if not results_path.exists():
        raise FileNotFoundError(f"Missing results.json in {run_dir}")

    payload = json.loads(results_path.read_text(encoding="utf-8"))
    state.setdefault("tasks", {})
    state.setdefault("disciplines", {})

    # Fusion par tâche sans écraser une mesure valide antérieure par une entrée non mesurée
    for entry in payload.get("tasks", []):
        tid = str(entry.get("id", ""))
        if not tid:
            continue
        prev = state["tasks"].get(tid, {})
        new_measured = bool(entry.get("measured", False))
        if prev.get("measured") is True and not new_measured:
            continue
        tot_tok, in_tok, out_tok = _extract_token_counts(entry.get("tokens"))
        state["tasks"][tid] = {
            "discipline": discipline,
            "score": float(entry.get("score", 0.0) or 0.0),
            "reward": entry.get("reward"),
            "measured": new_measured,
            "status": str(entry.get("status", "")),
            "seconds": entry.get("seconds"),
            "total_tokens": tot_tok,
            "input_tokens": in_tok,
            "output_tokens": out_tok,
            "run_dir": str(run_dir),
        }

    # Calcul de l'avancement global de la spécialité
    all_ids = [str(t["id"]) for t in discipline_tasks]
    measured_ids = [tid for tid in all_ids if state["tasks"].get(tid, {}).get("measured") is True]
    disc_rec = state["disciplines"].setdefault(discipline, {"run_dirs": []})
    run_dirs: List[str] = list(disc_rec.get("run_dirs", []))
    run_str = str(run_dir)
    if run_str not in run_dirs:
        run_dirs.append(run_str)

    disc_rec["run_dirs"] = run_dirs
    disc_rec["measured"] = len(measured_ids)
    disc_rec["total"] = len(all_ids)
    disc_rec["status"] = "done" if len(measured_ids) == len(all_ids) and all_ids else "partial"
    disc_rec["last_run_at"] = _utc_now_iso()
    return state


def export_metrics_csv(
    state: Dict[str, Any],
    all_tasks: Dict[str, List[Dict[str, Any]]],
    csv_path: Path,
) -> None:
    """
    @definition : Exporte un CSV consolidé compatible avec generate_writeup_figures.py --metrics-csv.
    @args/params : state (dict), all_tasks (dict {discipline: [tasks]}), csv_path (Path).
    @return : None
    """
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    known = state.get("tasks", {})
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for key, _ in DISCIPLINE_ORDER:
            for task in all_tasks.get(key, []):
                tid = str(task["id"])
                rec = known.get(tid, {})
                writer.writerow(
                    {
                        "task_id": tid,
                        "discipline": key,
                        "grading": task.get("grading", ""),
                        "combined_score": rec.get("score", "") if rec else "",
                        "reward": rec.get("reward", "") if rec and rec.get("reward") is not None else "",
                        "measured": rec.get("measured", False) if rec else False,
                        "status": rec.get("status", "not_run") if rec else "not_run",
                        "seconds": rec.get("seconds", "") if rec and rec.get("seconds") is not None else "",
                        "total_tokens": rec.get("total_tokens", "") if rec and rec.get("total_tokens") is not None else "",
                        "input_tokens": rec.get("input_tokens", "") if rec and rec.get("input_tokens") is not None else "",
                        "output_tokens": rec.get("output_tokens", "") if rec and rec.get("output_tokens") is not None else "",
                        "run_dir": rec.get("run_dir", "") if rec else "",
                    }
                )


def _pick_next_discipline(state: Dict[str, Any], by_disc: Dict[str, List[Dict[str, Any]]]) -> Optional[str]:
    """
    @definition : Retourne la première spécialité dont toutes les tâches ne sont pas encore mesurées.
    @args/params : state (dict), by_disc (dict).
    @return : Clé de spécialité ('structural', ...) ou None si les 29 tâches sont terminées.
    """
    for key, _ in DISCIPLINE_ORDER:
        pending = select_tasks_to_run(by_disc.get(key, []), state, key, resume=True)
        if pending:
            return key
    return None


def print_status(
    state: Dict[str, Any],
    by_disc: Dict[str, List[Dict[str, Any]]],
    repo_root: Path,
) -> None:
    """
    @definition : Affiche le tableau d'avancement des 4 journées Lot 3B et la commande suivante.
    @args/params : state (dict), by_disc (dict), repo_root (Path).
    @return : None
    """
    known = state.get("tasks", {})
    artifacts_dir = repo_root / "artifacts"
    total_tasks = 0
    total_measured = 0
    total_artifacts = 0

    print("=== Lot 3B — 4-Day Discipline Progress ===")
    print(f"Frozen harness.tree: {state.get('frozen_harness_tree') or '(not frozen yet)'}")
    print(f"{'Day':<4} {'Discipline':<12} {'Measured':<10} {'Artifacts':<11} {'Mean Score':<11} {'Status'}")
    print("-" * 64)
    for idx, (key, _) in enumerate(DISCIPLINE_ORDER, start=1):
        tasks = by_disc.get(key, [])
        ids = [str(t["id"]) for t in tasks]
        measured_recs = [known[tid] for tid in ids if known.get(tid, {}).get("measured") is True]
        art_count = sum(1 for tid in ids if (artifacts_dir / tid).is_dir())
        mean_score = (
            sum(float(r.get("score", 0.0) or 0.0) for r in measured_recs) / len(measured_recs)
            if measured_recs
            else 0.0
        )
        if len(measured_recs) == len(ids) and ids:
            status = "done"
        elif measured_recs:
            status = "partial"
        else:
            status = "pending"
        total_tasks += len(ids)
        total_measured += len(measured_recs)
        total_artifacts += art_count
        score_str = f"{mean_score:.3f}" if measured_recs else "-"
        print(
            f"{idx:<4} {key:<12} {len(measured_recs)}/{len(ids):<8} "
            f"{art_count}/{len(ids):<9} {score_str:<11} {status}"
        )
    print("-" * 64)
    print(f"TOTAL measured: {total_measured}/{total_tasks} | artifacts/ folders: {total_artifacts}/{total_tasks}")

    next_disc = _pick_next_discipline(state, by_disc)
    if next_disc:
        print(
            f"Next command: uv run --no-sync python scripts/run_lot3b_by_discipline.py "
            f"--discipline {next_disc} --env-file local.env --prune-docker"
        )
    else:
        print("All 4 disciplines complete! Run: uv run --no-sync python -m kit artifacts .")


def build_eval_command(
    repo_root: Path,
    task_ids: List[str],
    out_dir: Path,
    env_file: Optional[Path],
    trials: int = 1,
    attempts: int = 3,
) -> List[str]:
    """
    @definition : Construit la ligne de commande eval/run.py pour un sous-ensemble de tâches.
    @args/params : repo_root (Path), task_ids (list), out_dir (Path), env_file (Path|None), trials (int), attempts (int).
    @return : Liste d'arguments prête pour subprocess.run.
    """
    cmd = [
        _resolve_uv_bin(),
        "run",
        "--no-sync",
        "python",
        "eval/run.py",
        str(repo_root),
        "--split",
        "all",
        "--tasks",
        ",".join(task_ids),
        "--out",
        str(out_dir),
        "--trials",
        str(trials),
        "--attempts",
        str(attempts),
    ]
    if env_file is not None:
        cmd.extend(["--env-file", str(env_file)])
    return cmd


def _build_parser() -> argparse.ArgumentParser:
    """
    @definition : Construit le parseur CLI du runner incrémental Lot 3B.
    @args/params : Aucun.
    @return : Instance argparse.ArgumentParser configurée.
    """
    parser = argparse.ArgumentParser(description="Run Lot 3B dev-set evaluation one discipline per day.")
    parser.add_argument("--status", action="store_true", help="Show 4-day discipline progress and exit.")
    parser.add_argument(
        "--discipline",
        choices=[key for key, _ in DISCIPLINE_ORDER] + ["next"],
        default="next",
        help="Discipline to execute (default: next incomplete).",
    )
    parser.add_argument("--env-file", type=Path, default=None, help="Env file with MODEL_PROXY_URL/KEY and HF_TOKEN.")
    parser.add_argument("--state-file", type=Path, default=Path("runs/lot3b_state.json"), help="Progress JSON path.")
    parser.add_argument("--metrics-csv", type=Path, default=Path("runs/lot3b_metrics.csv"), help="Consolidated CSV path.")
    parser.add_argument("--trials", type=int, default=1, help="Parallel Harbor trials (default: 1).")
    parser.add_argument("--attempts", type=int, default=3, help="Max attempts per task (default: 3).")
    parser.add_argument("--resume", dest="resume", action="store_true", default=True, help="Skip measured tasks.")
    parser.add_argument("--no-resume", dest="resume", action="store_false", help="Re-run all tasks of the discipline.")
    parser.add_argument("--prune-docker", action="store_true", help="Run 'docker image prune -f' after the run.")
    parser.add_argument("--regrade", action="store_true", help="Replay judge grading on the latest run of --discipline.")
    parser.add_argument("--dry-run", action="store_true", help="Run preflight and print command without executing.")
    parser.add_argument("--allow-tree-change", action="store_true", help="Allow running even if harness.tree drifted.")
    parser.add_argument("--force-low-disk", action="store_true", help="Override low free disk space guard.")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """
    @definition : Point d'entrée CLI orchestrant pré-vol, lancement eval/run.py, persistance et export CSV.
    @args/params : argv (list[str]|None) arguments optionnels pour tests unitaires.
    @return : Code de sortie entier (0 succès, 1 erreur ou échec partiel).
    """
    parser = _build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(__file__).resolve().parents[1]
    dev_set_path = repo_root / "eval" / "dev_set.yaml"

    by_disc = load_tasks_by_discipline(dev_set_path)
    state = load_state(args.state_file)

    if args.status:
        print_status(state, by_disc, repo_root)
        return 0

    # Détermination de la spécialité cible
    discipline = _pick_next_discipline(state, by_disc) if args.discipline == "next" else args.discipline
    if discipline is None:
        print("All 4 disciplines are already completely measured.")
        print_status(state, by_disc, repo_root)
        return 0

    disc_tasks = by_disc[discipline]

    # Mode regrade : rejoue le juge sur le dernier dossier de la spécialité
    if args.regrade:
        run_dirs = state.get("disciplines", {}).get(discipline, {}).get("run_dirs", [])
        if not run_dirs:
            print(f"[ERROR] No prior run directory recorded for discipline '{discipline}'.")
            return 1
        last_run = Path(run_dirs[-1])
        regrade_cmd = [_resolve_uv_bin(), "run", "--no-sync", "python", "eval/run.py", "--regrade", str(last_run)]
        if args.env_file is not None:
            regrade_cmd.extend(["--env-file", str(args.env_file)])
        print("Command:", " ".join(regrade_cmd))
        if args.dry_run:
            return 0
        proc = subprocess.run(regrade_cmd, cwd=repo_root, check=False)
        if (last_run / "results.json").exists():
            ingest_run_results(state, discipline, last_run, disc_tasks)
            save_state(args.state_file, state)
            export_metrics_csv(state, by_disc, args.metrics_csv)
        return proc.returncode

    # Sélection des tâches restantes (ou complètes avec --no-resume)
    task_ids = select_tasks_to_run(disc_tasks, state, discipline, resume=args.resume)
    if not task_ids:
        print(f"All tasks in '{discipline}' are already measured (use --no-resume to re-run).")
        print_status(state, by_disc, repo_root)
        return 0

    selected_meta = [t for t in disc_tasks if str(t["id"]) in set(task_ids)]
    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_dir = repo_root / "runs" / f"lot3b-{discipline}-{timestamp}"
    cmd = build_eval_command(
        repo_root=repo_root,
        task_ids=task_ids,
        out_dir=out_dir,
        env_file=args.env_file,
        trials=args.trials,
        attempts=args.attempts,
    )

    # Exécution des gardes pré-vol avant toute dépense de quota
    errors = check_preflight(
        repo_root=repo_root,
        discipline=discipline,
        tasks=selected_meta,
        env_file=args.env_file,
        state=state,
        allow_tree_change=args.allow_tree_change,
        force_low_disk=args.force_low_disk,
    )
    print(f"Discipline: {discipline} ({len(task_ids)}/{len(disc_tasks)} tasks)")
    print("Tasks:", ",".join(task_ids))
    print("Command:", " ".join(cmd))

    if args.dry_run:
        if errors:
            for err in errors:
                print(f"[PREFLIGHT FAIL] {err}")
        else:
            print("[PREFLIGHT PASS] Ready to run.")
        return 0

    if errors:
        for err in errors:
            print(f"[ERROR] {err}")
        return 1

    # Gel de harness.tree dès le premier run validé
    if not state.get("frozen_harness_tree"):
        state["frozen_harness_tree"] = compute_current_harness_tree(repo_root)
        save_state(args.state_file, state)

    # Lancement réel d'eval/run.py (les artefacts partiels sont conservés même en cas de coupure quota)
    exit_code = subprocess.run(cmd, cwd=repo_root, check=False).returncode

    # Ingestion systématique si results.json existe
    if (out_dir / "results.json").exists():
        ingest_run_results(state, discipline, out_dir, disc_tasks)
        save_state(args.state_file, state)
        export_metrics_csv(state, by_disc, args.metrics_csv)
        print(f"Saved state -> {args.state_file}")
        print(f"Saved metrics CSV -> {args.metrics_csv}")

    # Nettoyage Docker optionnel pour préserver l'espace disque entre deux journées
    if args.prune_docker:
        subprocess.run(["docker", "image", "prune", "-f"], check=False)

    # Vérification non bloquante de la couverture actuelle de artifacts/
    subprocess.run([_resolve_uv_bin(), "run", "--no-sync", "python", "-m", "kit", "artifacts", str(repo_root)], check=False)
    print_status(state, by_disc, repo_root)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
