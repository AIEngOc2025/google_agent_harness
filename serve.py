"""Point d'entrée WebSocket officiel PLE compatible avec taskbridge.run."""

import asyncio
import os
from typing import Optional

from openai import AsyncOpenAI

import taskbridge
from harness import run_bi_model_agent


def _resolve_budget_sec(session: taskbridge.Session) -> int:
    """
    @definition : Calcule le budget d'exécution en secondes depuis BUDGET_SEC ou session.limits.
    @args/params : session (taskbridge.Session) - session RPC active de la tâche.
    @return : int - budget temps maximal (>= 60 s) laissé au harnais.
    """
    env_budget = os.environ.get("BUDGET_SEC")
    if env_budget:
        return max(60, int(env_budget))
    # Déduire le budget depuis agent_timeout_sec avec une marge de clôture de 120 s
    limits = getattr(session, "limits", None) or {}
    raw_timeout = limits.get("agent_timeout_sec")
    if isinstance(raw_timeout, (int, float)) and raw_timeout > 0:
        return max(60, int(raw_timeout) - 120)
    return 3000


async def solve(session: taskbridge.Session) -> str:
    """
    @definition : Point d'entrée appelé par taskbridge pour résoudre chaque tâche PLE.
    @args/params : session (taskbridge.Session) - session RPC active de la tâche.
    @return : str - message final retourné à l'évaluateur.
    """
    model: Optional[str] = os.environ.get("MODEL_NAME") or os.environ.get("MODEL")
    if not model:
        raise RuntimeError("MODEL_NAME environment variable is required.")

    base_url = (
        os.environ.get("MODEL_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "http://host.docker.internal:8001/v1"
    )
    api_key = (
        os.environ.get("MODEL_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or "sk-placeholder"
    )

    # Timeout 1800 s aligné sur la limite d'inactivité du proxy egress officiel PLE
    active_client = AsyncOpenAI(
        base_url=base_url,
        api_key=api_key,
        max_retries=5,
        timeout=1800,
    )
    max_calls = int(os.environ.get("MAX_CALLS", os.environ.get("MAX_TURNS", "150")))
    phase1_max_calls = int(os.environ.get("PHASE1_MAX_CALLS", "6"))
    budget_sec = _resolve_budget_sec(session)
    max_output_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "8192"))

    try:
        result = await run_bi_model_agent(
            session=session,
            client=active_client,
            exploration_model=model,
            reasoning_model=model,
            max_calls=max_calls,
            phase1_max_calls=phase1_max_calls,
            budget_sec=budget_sec,
            max_output_tokens=max_output_tokens,
        )
        return str(result["final_message"])
    except (taskbridge.Cancelled, asyncio.CancelledError):
        return getattr(session, "final_message", "") or "Task cancelled before completion."


def main() -> None:
    """
    @definition : Démarre le serveur WebSocket taskbridge sur 0.0.0.0:$PORT.
    @args/params : Aucun.
    @return : None.
    """
    taskbridge.run(solve)


if __name__ == "__main__":
    main()
