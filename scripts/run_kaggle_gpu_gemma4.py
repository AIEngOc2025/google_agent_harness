import asyncio
import os
import subprocess
from pathlib import Path

from openai import AsyncOpenAI

from harness import run_bi_model_agent


class KaggleLocalSession:
    """
    @definition : Session locale minimaliste pour exécuter le harnais sur GPU Kaggle.
    @args/params : workdir (Path | str), instruction (str).
    @return : Instance KaggleLocalSession compatible avec run_bi_model_agent.
    """

    def __init__(self, workdir: Path | str, instruction: str) -> None:
        """
        @definition : Initialise le répertoire de travail et l'énoncé de la tâche.
        @args/params : workdir (Path | str), instruction (str).
        @return : None.
        """
        self.workdir = str(workdir)
        self.instruction = instruction

    def exec(self, cmd: str) -> dict:
        """
        @definition : Exécute une commande shell dans le workspace isolé.
        @args/params : cmd (str) - commande à exécuter.
        @return : dict contenant exit_code, stdout et stderr.
        """
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }


async def run_gpu_pilot() -> None:
    """
    @definition : Lance un pilote mono-modèle bi-agent sur serveur GPU local.
    @args/params : Aucun (paramètres lus depuis les variables d'environnement).
    @return : None.
    """
    base_url = os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:8000/v1")
    model_name = os.environ.get("LOCAL_LLM_MODEL", "google/gemma-4-27b-it")
    task_dir = Path(
        os.environ.get("PLE_TASK_DIR", "data/tasks/data-center-site-model")
    )
    instruction_path = task_dir / "instruction.md"
    instruction = (
        instruction_path.read_text(encoding="utf-8")
        if instruction_path.exists()
        else "Inspect workspace files and produce the required deliverable."
    )

    # Client OpenAI-compatible pointant vers vLLM / Ollama sur le GPU Kaggle
    client = AsyncOpenAI(base_url=base_url, api_key="local-gpu")
    session = KaggleLocalSession(workdir=task_dir, instruction=instruction)

    # Routage mono-modèle bi-agent conforme à AGENTS.md
    summary = await run_bi_model_agent(
        session=session,
        client=client,
        exploration_model=model_name,
        max_calls=150,
        phase1_max_calls=25,
        budget_sec=3000,
        max_output_tokens=8192,
    )
    print("PILOT_SUMMARY:", summary)


if __name__ == "__main__":
    asyncio.run(run_gpu_pilot())
