"""Script de comparaison A/B en modèle unique entre legacy-bi, mono et bi."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

# Liste officielle des 8 modèles google-cloud/<id> autorisés en compétition PLE
ALLOWED_MODELS = (
    "gemini-4-argon",
    "gemini-3.8-flash",
    "gemini-3.1-pro-preview",
    "claude-opus-5-5",
    "gpt-oss-120b",
    "glm-5.2",
    "gemma-4-26b",
    "llama-4-maverick",
)
ALLOWED_MODES = ("legacy-bi", "mono", "bi")

ADK_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ADK_DIR.parent
UV_BIN = os.environ.get("UV_BIN", "/Users/mpaga/.local/bin/uv")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """
    @definition : analyse les arguments CLI du script de comparaison A/B
    @args/params : argv (list[str] | None) arguments optionnels
    @return : argparse.Namespace paramètres de la campagne A/B
    """
    parser = argparse.ArgumentParser(
        description="Compare legacy-bi, mono et bi sur le dev set PLE en modèle unique."
    )
    parser.add_argument(
        "--tasks",
        default="data-hall-mep-routing-offset,data-center-site-model",
        help="Identifiants de tâches séparés par des virgules.",
    )
    parser.add_argument(
        "--modes",
        default="legacy-bi,mono,bi",
        help="Variantes à comparer séparées par des virgules.",
    )
    parser.add_argument(
        "--model",
        default="gemini-3.8-flash",
        help="Identifiant nu du modèle PLE unique (défaut : gemini-3.8-flash).",
    )
    parser.add_argument(
        "--env-file",
        default="../.env",
        help="Chemin du fichier env contenant MODEL_PROXY_URL, MODEL_PROXY_KEY et HF_TOKEN.",
    )
    parser.add_argument(
        "--base-port",
        type=int,
        default=8771,
        help="Port TCP de départ pour les serveurs taskbridge (défaut : 8771).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Affiche les commandes serveur et eval/run.py sans les exécuter.",
    )
    return parser.parse_args(argv)


def resolve_env_path(env_file: str) -> Path:
    """
    @definition : résout le chemin du fichier d'environnement par rapport à adk-ple-harness
    @args/params : env_file (str) chemin brut fourni en CLI
    @return : Path chemin résolu du fichier env
    """
    candidate = Path(env_file)
    if candidate.is_absolute():
        return candidate
    return (ADK_DIR / candidate).resolve()


def build_server_env(
    env_vars: dict[str, str | None],
    model_id: str,
) -> dict[str, str]:
    """
    @definition : construit l'environnement du serveur taskbridge en forçant le modèle unique
    @args/params : env_vars (dict) variables lues depuis env-file, model_id (str) identifiant nu du modèle
    @return : dict[str, str] variables d'environnement pour serve_adk.py
    """
    env = os.environ.copy()
    for key, val in env_vars.items():
        if val is not None:
            env[key] = val

    proxy_url = (env.get("MODEL_PROXY_URL") or "").strip()
    if proxy_url:
        env["MODEL_BASE_URL"] = proxy_url.rstrip("/") + "/v1"
        env["OPENAI_BASE_URL"] = env["MODEL_BASE_URL"]

    proxy_key = (env.get("MODEL_PROXY_KEY") or "").strip()
    if proxy_key:
        env["MODEL_API_KEY"] = proxy_key
        env["OPENAI_API_KEY"] = proxy_key

    # imposition du modèle unique pour l'exploration et le raisonnement
    env["MODEL_NAME"] = model_id
    env["EXPLORATION_MODEL"] = model_id
    env["REASONING_MODEL"] = model_id
    env.setdefault("MAX_CALLS", "90")
    env.setdefault("BUDGET_SEC", "3000")
    return env


def wait_for_port(
    port: int,
    proc: subprocess.Popen[Any],
    timeout_sec: float = 60.0,
) -> None:
    """
    @definition : attend qu'un serveur TCP local accepte les connexions sur le port donné
    @args/params : port (int) port TCP, proc (Popen) processus serveur, timeout_sec (float) délai maximal
    @return : None
    """
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"Le serveur serve_adk s'est arrêté prématurément (code {proc.returncode})."
            )
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return
        except OSError:
            time.sleep(0.25)
    raise TimeoutError(f"Le port {port} n'est pas prêt après {timeout_sec:.0f} s.")


def format_tokens(tokens: Any) -> str:
    """
    @definition : formate de manière tolérante le dictionnaire de tokens d'une tâche
    @args/params : tokens (Any) dictionnaire ou valeur brute de tokens
    @return : str résumé lisible des tokens ou N/A
    """
    if not isinstance(tokens, dict) or not tokens:
        return "N/A"
    inp = tokens.get("input", tokens.get("input_tokens", "N/A"))
    out = tokens.get("output", tokens.get("output_tokens", "N/A"))
    return f"in={inp}, out={out}"


def parse_results_file(mode: str, results_path: Path) -> tuple[list[dict[str, Any]], str]:
    """
    @definition : extrait de manière tolérante les métriques par tâche depuis results.json
    @args/params : mode (str) variante évaluée, results_path (Path) chemin vers results.json
    @return : tuple[list[dict[str, Any]], str] lignes extraites et moyenne formatée
    """
    if not results_path.exists():
        return [
            {
                "mode": mode,
                "task_id": "N/A",
                "status": "NO_RESULTS",
                "score": "N/A",
                "duration": "N/A",
                "tokens": "N/A",
            }
        ], "N/A"

    try:
        payload = json.loads(results_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [
            {
                "mode": mode,
                "task_id": "N/A",
                "status": "ERROR",
                "score": "N/A",
                "duration": "N/A",
                "tokens": "N/A",
            }
        ], "N/A"

    rows: list[dict[str, Any]] = []
    numeric_scores: list[float] = []
    for task in payload.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        score_val = task.get("score")
        if isinstance(score_val, (int, float)):
            numeric_scores.append(float(score_val))
            score_str = f"{score_val:.4f}"
        else:
            score_str = "N/A"

        # conservation explicite des statuts ERROR / NO_DELIVERABLE / non mesurés
        status_val = task.get("status") or task.get("kind") or "N/A"
        if task.get("measured") is False and status_val == "N/A":
            status_val = "UNMEASURED"

        duration_val = task.get("seconds", task.get("duration_sec"))
        duration_str = (
            f"{duration_val:.1f}s"
            if isinstance(duration_val, (int, float))
            else "N/A"
        )
        rows.append(
            {
                "mode": mode,
                "task_id": str(task.get("id") or "N/A"),
                "status": str(status_val),
                "score": score_str,
                "duration": duration_str,
                "tokens": format_tokens(task.get("tokens")),
            }
        )

    if not rows:
        rows.append(
            {
                "mode": mode,
                "task_id": "N/A",
                "status": "NO_TASKS",
                "score": "N/A",
                "duration": "N/A",
                "tokens": "N/A",
            }
        )

    mean_val = payload.get("score")
    if isinstance(mean_val, (int, float)):
        mean_str = f"{mean_val:.4f}"
    elif numeric_scores:
        mean_str = f"{sum(numeric_scores) / len(numeric_scores):.4f}"
    else:
        mean_str = "N/A"
    return rows, mean_str


def write_markdown_report(
    output_path: Path,
    model_id: str,
    tasks_csv: str,
    all_rows: list[dict[str, Any]],
    mode_means: list[tuple[str, str]],
) -> None:
    """
    @definition : génère le tableau Markdown de synthèse dans ab_results.md
    @args/params : output_path (Path), model_id (str), tasks_csv (str), all_rows (list), mode_means (list)
    @return : None
    """
    lines = [
        "# Comparaison A/B PLE (modèle unique)",
        "",
        f"- **Modèle unique** : `google-cloud/{model_id}`",
        f"- **Tâches** : `{tasks_csv}`",
        "",
        "## Détail par tâche",
        "",
        "| Mode | Tâche | Statut | Score | Durée | Tokens |",
        "|---|---|---|---|---|---|",
    ]
    for row in all_rows:
        lines.append(
            f"| {row['mode']} | {row['task_id']} | {row['status']} | "
            f"{row['score']} | {row['duration']} | {row['tokens']} |"
        )

    lines.extend(
        [
            "",
            "## Moyenne par mode",
            "",
            "| Mode | Score moyen |",
            "|---|---|",
        ]
    )
    for mode, mean_str in mode_means:
        lines.append(f"| {mode} | {mean_str} |")

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """
    @definition : orchestre l'exécution A/B des variantes et produit le rapport Markdown
    @args/params : argv (list[str] | None) arguments CLI optionnels
    @return : int code de retour du processus
    """
    args = parse_args(argv)
    model_id = args.model.strip()
    if model_id.startswith("google-cloud/"):
        model_id = model_id[len("google-cloud/") :]
    if model_id not in ALLOWED_MODELS:
        print(
            f"Erreur : modèle {args.model!r} non autorisé. "
            f"Choix valides : {', '.join(ALLOWED_MODELS)}",
            file=sys.stderr,
        )
        return 2

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    invalid_modes = [m for m in modes if m not in ALLOWED_MODES]
    if not modes or invalid_modes:
        print(
            f"Erreur : mode(s) invalide(s) {invalid_modes!r}. "
            f"Choix valides : {', '.join(ALLOWED_MODES)}",
            file=sys.stderr,
        )
        return 2

    env_path = resolve_env_path(args.env_file)
    env_vars = dotenv_values(env_path) if env_path.exists() else {}
    server_env = build_server_env(env_vars, model_id=model_id)

    all_rows: list[dict[str, Any]] = []
    mode_means: list[tuple[str, str]] = []

    for idx, mode in enumerate(modes):
        port = args.base_port + idx
        out_dir = f"runs/ab-{mode}"
        serve_cmd = [
            UV_BIN,
            "run",
            "python",
            "serve_adk.py",
            "--mode",
            mode,
            "--port",
            str(port),
        ]
        eval_cmd = [
            UV_BIN,
            "run",
            "python",
            "eval/run.py",
            "--url",
            f"ws://127.0.0.1:{port}",
            "--name",
            f"adk-{mode}",
            "--model",
            f"google-cloud/{model_id}",
            "--tasks",
            args.tasks,
            "--env-file",
            str(env_path),
            "--out",
            out_dir,
            "--no-export",
        ]

        if args.dry_run:
            print(f"[{mode}] serveur (cwd={ADK_DIR}): {shlex.join(serve_cmd)}")
            print(f"[{mode}] eval (cwd={REPO_ROOT}): {shlex.join(eval_cmd)}")
            continue

        # démarrage du serveur taskbridge puis exécution de eval/run.py
        proc = subprocess.Popen(serve_cmd, cwd=ADK_DIR, env=server_env)
        try:
            wait_for_port(port, proc, timeout_sec=60.0)
            subprocess.run(eval_cmd, cwd=REPO_ROOT, env=server_env, check=False)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

        results_path = REPO_ROOT / out_dir / "results.json"
        rows, mean_str = parse_results_file(mode, results_path)
        all_rows.extend(rows)
        mode_means.append((mode, mean_str))

    if not args.dry_run:
        report_path = ADK_DIR / "ab_results.md"
        write_markdown_report(report_path, model_id, args.tasks, all_rows, mode_means)
        print(f"Rapport A/B écrit dans {report_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
