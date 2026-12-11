"""Serveur taskbridge exposant les modes mono, bi et legacy-bi pour PLE."""

from __future__ import annotations

import argparse
import os

from dotenv import load_dotenv

import taskbridge
from app.ple_bridge import solve_session


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """
    @definition : analyse les arguments CLI du serveur taskbridge ADK
    @args/params : argv (list[str] | None) liste optionnelle d'arguments
    @return : argparse.Namespace configuration --mode et --port
    """
    parser = argparse.ArgumentParser(
        description="Serveur taskbridge pour comparer ADK mono/bi et legacy-bi."
    )
    parser.add_argument(
        "--mode",
        choices=["mono", "bi", "legacy-bi"],
        default=os.environ.get("ADK_MODE", "mono"),
        help="Variante d'agent à exécuter (défaut : ADK_MODE ou mono).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8765")),
        help="Port d'écoute WebSocket taskbridge (défaut : PORT ou 8765).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """
    @definition : démarre le serveur WebSocket taskbridge avec les budgets symétriques PLE
    @args/params : argv (list[str] | None) arguments CLI optionnels
    @return : None
    """
    load_dotenv()
    args = parse_args(argv)
    max_calls = int(os.environ.get("MAX_CALLS", "150"))
    budget_sec = int(os.environ.get("BUDGET_SEC", "3000"))

    async def handler(session: taskbridge.Session) -> str:
        """
        @definition : gestionnaire asynchrone invoqué par taskbridge pour chaque tâche
        @args/params : session (taskbridge.Session) session active de la tâche
        @return : str réponse finale envoyée à l'évaluateur
        """
        return await solve_session(
            session=session,
            mode=args.mode,
            max_calls=max_calls,
            budget_sec=budget_sec,
        )

    print(
        f"Démarrage serve_adk mode={args.mode} port={args.port} "
        f"max_calls={max_calls} budget_sec={budget_sec}",
        flush=True,
    )
    taskbridge.run(handler, port=args.port)


if __name__ == "__main__":
    main()
