"""Tests unitaires hors ligne des outils ADK branchés sur taskbridge.Session."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from app.tools import (
    execute_command,
    list_workspace_files,
    read_workspace_file,
    set_session,
    write_workspace_file,
    CURRENT_SESSION,
)


class FakeTaskError(RuntimeError):
    """Exception simulant taskbridge.TaskError."""


class FakeSession:
    """Fausse session taskbridge exécutant les opérations dans un dossier temporaire."""

    def __init__(self, workdir: Path, remaining_sec: float | None = 3600.0) -> None:
        """
        @definition : initialise une fausse session taskbridge sur un dossier local
        @args/params : workdir (Path) répertoire de travail simulé, remaining_sec (float | None) temps restant
        @return : None
        """
        self.workdir = str(workdir)
        self._root = workdir
        self._remaining_sec = remaining_sec
        self.instruction = "Résoudre la tâche de test."
        self.logs: list[str] = []
        self.usages: list[dict[str, Any]] = []

    def time_left(self) -> float | None:
        """
        @definition : retourne le temps restant simulé
        @args/params : aucun
        @return : float | None secondes restantes
        """
        return self._remaining_sec

    async def exec(self, command: str, timeout_sec: int = 120) -> dict[str, Any]:
        """
        @definition : exécute une commande bash dans le dossier temporaire
        @args/params : command (str) commande shell, timeout_sec (int) délai maximal
        @return : dict résultat contenant exit_code, output, truncated et timed_out
        """
        try:
            proc = subprocess.run(
                ["bash", "-c", command],
                cwd=self._root,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            output = (proc.stdout or "") + (proc.stderr or "")
            return {
                "exit_code": proc.returncode,
                "output": output,
                "truncated": False,
                "timed_out": False,
            }
        except subprocess.TimeoutExpired:
            return {
                "exit_code": -1,
                "output": "timeout",
                "truncated": False,
                "timed_out": True,
            }

    async def read_file(self, path: str) -> bytes:
        """
        @definition : lit un fichier depuis le dossier temporaire
        @args/params : path (str) chemin relatif ou absolu dans le dossier simulé
        @return : bytes contenu brut du fichier
        """
        target = Path(path) if Path(path).is_absolute() else (self._root / path)
        if not target.exists():
            raise FakeTaskError(f"Fichier introuvable : {path}")
        return target.read_bytes()

    async def write_file(
        self, path: str, data: bytes | str, append: bool = False
    ) -> int:
        """
        @definition : écrit des données dans un fichier du dossier temporaire
        @args/params : path (str) chemin cible, data (bytes | str) contenu, append (bool) ajout en fin
        @return : int taille finale du fichier en octets
        """
        target = Path(path) if Path(path).is_absolute() else (self._root / path)
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = data.encode("utf-8") if isinstance(data, str) else data
        if append and target.exists():
            raw = target.read_bytes() + raw
        target.write_bytes(raw)
        return target.stat().st_size

    async def log(self, text: str) -> None:
        """
        @definition : enregistre un message de log simulé
        @args/params : text (str) message
        @return : None
        """
        self.logs.append(text)

    async def usage(
        self,
        model: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> None:
        """
        @definition : enregistre les compteurs de tokens simulés
        @args/params : model (str), input_tokens (int), output_tokens (int), cache_read_tokens (int)
        @return : None
        """
        self.usages.append(
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cache_read_tokens": cache_read_tokens,
            }
        )


@pytest.mark.asyncio
async def test_tools_without_active_session() -> None:
    """
    @definition : vérifie que chaque outil retourne une erreur propre sans session active
    @args/params : aucun
    @return : None
    """
    # réinitialisation explicite pour garantir l'absence de session
    token = CURRENT_SESSION.set(None)
    try:
        assert (await list_workspace_files())["status"] == "error"
        assert (await read_workspace_file("a.txt"))["status"] == "error"
        assert (await write_workspace_file("a.txt", "x"))["status"] == "error"
        assert (await execute_command("echo hi"))["status"] == "error"
    finally:
        CURRENT_SESSION.reset(token)


@pytest.mark.asyncio
async def test_tools_success_and_error_cases(tmp_path: Path) -> None:
    """
    @definition : teste les cas nominaux et d'erreur des quatre outils taskbridge
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """
    (tmp_path / "notes.txt").write_text("ligne1\nligne2\nligne3\n", encoding="utf-8")
    (tmp_path / "model.bin").write_bytes(b"\x00\x01\x02bin")

    session = FakeSession(tmp_path)
    token = set_session(session)
    try:
        # listage nominal
        listed = await list_workspace_files()
        assert listed["status"] == "success"
        assert "./notes.txt" in listed["files"]

        # lecture nominale avec bornes de lignes
        read_ok = await read_workspace_file("notes.txt", start_line=2, end_line=3)
        assert read_ok["status"] == "success"
        assert read_ok["content"] == "ligne2\nligne3"

        # lecture fichier manquant
        read_missing = await read_workspace_file("absent.txt")
        assert read_missing["status"] == "error"

        # détection de fichier binaire
        read_bin = await read_workspace_file("model.bin")
        assert read_bin["status"] == "error"
        assert "execute_command" in read_bin["message"]

        # plage de lignes invalide
        read_bad_range = await read_workspace_file("notes.txt", start_line=5, end_line=2)
        assert read_bad_range["status"] == "error"

        # écriture avec sous-dossier imbriqué
        write_ok = await write_workspace_file("submission/out.txt", "bonjour")
        assert write_ok["status"] == "success"
        assert write_ok["bytes_written"] == 7
        assert (tmp_path / "submission" / "out.txt").read_text(encoding="utf-8") == "bonjour"

        # commande réussie et commande en erreur
        cmd_ok = await execute_command("echo calcul_ok")
        assert cmd_ok["status"] == "success"
        assert "calcul_ok" in cmd_ok["output"]

        cmd_fail = await execute_command("exit 2")
        assert cmd_fail["status"] == "error"
        assert cmd_fail["exit_code"] == 2
    finally:
        CURRENT_SESSION.reset(token)


@pytest.mark.asyncio
async def test_tools_timeout_and_task_error(tmp_path: Path) -> None:
    """
    @definition : vérifie la gestion des timeouts et des exceptions TaskError dans les outils
    @args/params : tmp_path (Path) dossier temporaire pytest
    @return : None
    """

    class BrokenSession(FakeSession):
        """Session levant FakeTaskError ou simulant un timeout."""

        async def exec(self, command: str, timeout_sec: int = 120) -> dict[str, Any]:
            """
            @definition : simule un timeout ou une erreur taskbridge selon la commande
            @args/params : command (str), timeout_sec (int)
            @return : dict résultat simulé
            """
            if "find " in command:
                raise FakeTaskError("RPC indisponible")
            return {
                "exit_code": -1,
                "output": "délai dépassé",
                "truncated": False,
                "timed_out": True,
            }

        async def write_file(
            self, path: str, data: bytes | str, append: bool = False
        ) -> int:
            """
            @definition : simule un échec RPC lors de l'écriture
            @args/params : path (str), data (bytes | str), append (bool)
            @return : int jamais retourné
            """
            raise FakeTaskError("écriture refusée")

    session = BrokenSession(tmp_path)
    token = set_session(session)
    try:
        assert (await list_workspace_files())["status"] == "error"
        cmd_to = await execute_command("sleep 5")
        assert cmd_to["status"] == "error"
        assert cmd_to["timed_out"] is True
        assert (await write_workspace_file("out.txt", "abc"))["status"] == "error"
    finally:
        CURRENT_SESSION.reset(token)
