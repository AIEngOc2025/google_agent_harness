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


def _resolve_task_workdir(task_dir: Path) -> Path:
    """
    @definition : Résout le sous-dossier filesystem du workspace PLE si présent.
    @args/params : task_dir (Path) - dossier racine de la tâche téléchargée.
    @return : Path - chemin effectif du workspace d'exécution.
    """
    fs_root = task_dir / "environment" / "filesystem"
    if fs_root.is_dir():
        subdirs = sorted(p for p in fs_root.iterdir() if p.is_dir())
        if subdirs:
            return subdirs[0]
    return task_dir


def _load_task_context(task_dir: Path) -> tuple[Path, str]:
    """
    @definition : Résout et vérifie la présence du workspace et de l'instruction de la tâche avant de lancer le modèle.
    @args/params : task_dir (Path) - dossier racine de la tâche téléchargée.
    @return : tuple[Path, str] - (chemin du workspace, texte de l'instruction).
    """
    workdir = _resolve_task_workdir(task_dir)
    instruction_path = task_dir / "instruction.md"
    if not instruction_path.exists():
        instruction_path = workdir / "Task.md"
    # Échec immédiat si Cellule 4 (snapshot_download) n'a pas été exécutée
    if not workdir.is_dir() or not instruction_path.is_file():
        raise FileNotFoundError(
            f"Task workspace or instruction missing under '{task_dir}'. "
            "Run the task download step (Cell 4) first."
        )
    return (workdir, instruction_path.read_text(encoding="utf-8"))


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
    # Vérifier immédiatement que le workspace et l'instruction existent
    workdir, instruction = _load_task_context(task_dir)

    # Client OpenAI-compatible (serveur local GPU ou endpoint Gemini API)
    api_key = (
        os.environ.get("LOCAL_LLM_API_KEY")
        or os.environ.get("GEMINI_API_KEY")
        or "local-gpu"
    )
    client = AsyncOpenAI(base_url=base_url, api_key=api_key)
    session = KaggleLocalSession(workdir=workdir, instruction=instruction)

    # Routage mono-modèle bi-agent conforme à AGENTS.md (plafond 8192 pour accélérer les tours GPU)
    local_max_output = int(os.environ.get("LOCAL_LLM_MAX_OUTPUT_TOKENS", "8192"))
    summary = await run_bi_model_agent(
        session=session,
        client=client,
        exploration_model=model_name,
        max_calls=150,
        # Plafond réduit : A-101/A-301 sont déjà préchargées en Phase 1
        phase1_max_calls=6,
        budget_sec=3000,
        max_output_tokens=local_max_output,
    )
    mem_path = workdir / ".ple_scratch" / "working_memory.json"
    print("WORKDIR:", workdir)
    print("MEMORY_EXISTS:", mem_path.exists())
    print("PILOT_SUMMARY:", summary)


if __name__ == "__main__":
    asyncio.run(run_gpu_pilot())
