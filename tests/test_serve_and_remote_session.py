"""Tests unitaires de serve.py et du mode officiel 2-conteneurs (RPC distant + MCP)."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

import harness
import serve
import taskbridge


class _FakeRemoteSession:
    """
    @definition : Session taskbridge simulée pour valider le routage distant 2-conteneurs et MCP.
    @args/params : Aucun (état initialisé en mémoire).
    @return : Instance simulée compatible avec run_tool et run_bi_model_agent.
    """

    def __init__(
        self,
        workdir: str = "/nonexistent_ple_remote_ws",
        mcp_servers: List[Dict[str, Any]] | None = None,
        limits: Dict[str, Any] | None = None,
    ) -> None:
        self.workdir = workdir
        self.instruction = "Compute 6 * 7 and call MCP tool."
        self.mcp_servers = mcp_servers or []
        self.limits = limits or {}
        self.final_message = ""
        self.cancelled = asyncio.Event()
        self.exec_calls: List[str] = []
        self.written_files: Dict[str, str] = {}
        self.usage_records: List[Dict[str, Any]] = []
        self.files: Dict[str, bytes] = {
            "notes/spec.txt": b"line1\nline2\nline3\n",
        }

    def time_left(self) -> float | None:
        """
        @definition : Retourne le temps restant simulé.
        @args/params : Aucun.
        @return : float | None - None (pas d'échéance forcée).
        """
        return None

    async def exec(self, command: str, timeout_sec: int = 120) -> Dict[str, Any]:
        """
        @definition : Simule l'exécution shell distante dans le conteneur tâche.
        @args/params : command (str), timeout_sec (int).
        @return : Dict[str, Any] - sortie simulée.
        """
        self.exec_calls.append(command)
        if "find " in command:
            return {"exit_code": 0, "output": "./notes/spec.txt\n./task.md\n", "timed_out": False}
        if "python3 -c" in command:
            return {"exit_code": 0, "output": "42\n", "timed_out": False}
        return {"exit_code": 0, "output": f"ran:{command}", "timed_out": False}

    async def read_file(self, path: str) -> bytes:
        """
        @definition : Retourne le contenu binaire simulé d'un fichier distant.
        @args/params : path (str) - chemin relatif du fichier.
        @return : bytes - contenu du fichier.
        """
        if path in self.files:
            return self.files[path]
        raise FileNotFoundError(path)

    async def write_file(self, path: str, data: str | bytes, append: bool = False) -> int:
        """
        @definition : Stocke le fichier écrit dans le dictionnaire distant simulé.
        @args/params : path (str), data (str | bytes), append (bool).
        @return : int - taille écrite en octets.
        """
        text = data.decode("utf-8") if isinstance(data, bytes) else data
        if append and path in self.written_files:
            self.written_files[path] += text
        else:
            self.written_files[path] = text
        return len(self.written_files[path].encode("utf-8"))

    async def http(
        self,
        url: str,
        method: str = "GET",
        headers: Dict[str, str] | None = None,
        body: bytes = b"",
        timeout_sec: int = 120,
    ) -> Dict[str, Any]:
        """
        @definition : Simule un serveur MCP Streamable HTTP via JSON-RPC.
        @args/params : url, method, headers, body, timeout_sec.
        @return : Dict[str, Any] - réponse HTTP JSON-RPC.
        """
        payload = json.loads(body.decode("utf-8"))
        method_name = payload.get("method")
        req_id = payload.get("id")
        if method_name == "initialize":
            resp_obj = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"protocolVersion": "2025-06-18", "capabilities": {}},
            }
        elif method_name == "notifications/initialized":
            return {"status": 202, "headers": {}, "body": b"", "truncated": False}
        elif method_name == "tools/list":
            resp_obj = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "tools": [
                        {
                            "name": "get_secret_code",
                            "description": "Returns the verification code.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {"key": {"type": "string"}},
                            },
                        }
                    ]
                },
            }
        elif method_name == "tools/call":
            args = (payload.get("params") or {}).get("arguments") or {}
            resp_obj = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"CODE-{args.get('key', '')}"}]
                },
            }
        else:
            resp_obj = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": "unknown"}}
        return {
            "status": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(resp_obj).encode("utf-8"),
            "truncated": False,
        }

    async def usage(
        self,
        model: str,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cache_read_tokens: int = 0,
    ) -> None:
        """
        @definition : Enregistre les statistiques d'usage tokens émises par le harnais.
        @args/params : model, input_tokens, output_tokens, cache_read_tokens.
        @return : None.
        """
        self.usage_records.append(
            {
                "model": model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            }
        )


def test_serve_main_calls_taskbridge_run_and_solve_handles_cancel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """
    @definition : Vérifie que serve.main appelle taskbridge.run(serve.solve) et que solve gère Cancelled/budget.
    @args/params : monkeypatch (pytest.MonkeyPatch).
    @return : None.
    """
    called: List[Any] = []
    monkeypatch.setattr(taskbridge, "run", lambda handler: called.append(handler))
    serve.main()
    assert called == [serve.solve]

    # Vérifier le calcul dynamique du budget depuis agent_timeout_sec
    monkeypatch.delenv("BUDGET_SEC", raising=False)
    sess = _FakeRemoteSession(limits={"agent_timeout_sec": 7200})
    assert serve._resolve_budget_sec(sess) == 7080

    # Vérifier la clôture propre sur taskbridge.Cancelled
    captured_budget: List[int] = []

    async def _fake_bi_model(**kwargs: Any) -> Dict[str, Any]:
        captured_budget.append(kwargs["budget_sec"])
        raise taskbridge.Cancelled()

    monkeypatch.setenv("MODEL_NAME", "gemini-3.8-flash")
    monkeypatch.setattr(serve, "run_bi_model_agent", _fake_bi_model)
    sess.final_message = "partial summary"
    out = asyncio.run(serve.solve(sess))
    assert captured_budget == [7080]
    assert out == "partial summary"


def test_remote_two_container_tools_and_mcp_routing(tmp_path: Path) -> None:
    """
    @definition : Vérifie le routage distant bash/fichiers/Python et la découverte/exécution MCP.
    @args/params : tmp_path (Path) - chemin inexistant simulé.
    @return : None.
    """
    missing_dir = tmp_path / "does_not_exist_locally"
    sess = _FakeRemoteSession(
        workdir=str(missing_dir),
        mcp_servers=[{"name": "calc-srv", "url": "http://127.0.0.1:9000/mcp"}],
    )

    # Routage bash -> session.exec
    bash_out = asyncio.run(
        harness.run_tool(sess, "bash", json.dumps({"command": "echo hi"}), work_dir=missing_dir)
    )
    assert "ran:echo hi" in bash_out

    # Routage list_workspace_files / read_workspace_file / write_workspace_file / execute_python_code
    listed = json.loads(
        asyncio.run(harness.run_tool(sess, "list_workspace_files", "{}", work_dir=missing_dir))
    )
    assert "notes/spec.txt" in listed

    read_out = asyncio.run(
        harness.run_tool(
            sess,
            "read_workspace_file",
            json.dumps({"file_path": "notes/spec.txt", "max_lines": 2}),
            work_dir=missing_dir,
        )
    )
    assert read_out == "line1\nline2"

    write_out = asyncio.run(
        harness.run_tool(
            sess,
            "write_workspace_file",
            json.dumps({"file_path": "output/ok.txt", "content": "done"}),
            work_dir=missing_dir,
        )
    )
    assert "Wrote output/ok.txt" in write_out
    assert sess.written_files["output/ok.txt"] == "done"

    py_out = json.loads(
        asyncio.run(
            harness.run_tool(
                sess,
                "execute_python_code",
                json.dumps({"code": "print(6 * 7)"}),
                work_dir=missing_dir,
            )
        )
    )
    assert py_out["exit_code"] == 0 and "42" in py_out["output"]

    # Découverte et appel d'un outil MCP distant
    mcp_tools, mcp_registry = asyncio.run(harness._discover_mcp_tools(sess))
    assert len(mcp_tools) == 1
    fn_name = mcp_tools[0]["function"]["name"]
    assert fn_name == "mcp__calc-srv__get_secret_code"

    mcp_res = asyncio.run(
        harness.run_tool(
            sess,
            fn_name,
            json.dumps({"key": "ALPHA"}),
            work_dir=missing_dir,
            mcp_registry=mcp_registry,
        )
    )
    assert "CODE-ALPHA" in mcp_res


def test_run_bi_model_agent_stops_cleanly_when_cancelled(tmp_path: Path) -> None:
    """
    @definition : Vérifie l'arrêt propre de run_bi_model_agent (conteneur lecture seule) lorsque session.cancelled est activé.
    @args/params : tmp_path (Path) - chemin inexistant simulé.
    @return : None.
    """
    missing_dir = tmp_path / "remote_ro_ws"
    sess = _FakeRemoteSession(workdir=str(missing_dir))
    sess.final_message = "cancelled cleanly"
    sess.cancelled.set()

    dummy_client = SimpleNamespace(chat=SimpleNamespace(completions=None))
    summary = asyncio.run(
        harness.run_bi_model_agent(
            session=sess,
            client=dummy_client,
            exploration_model="gemini-3.8-flash",
        )
    )
    assert summary["final_message"] == "cancelled cleanly"
    assert summary["phase1_calls"] == 0


def test_serve_passes_phase1_max_calls_cap(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    @definition : Vérifie que serve.solve transmet phase1_max_calls=6 par défaut et respecte PHASE1_MAX_CALLS.
    @args/params : monkeypatch (pytest.MonkeyPatch).
    @return : None.
    """
    captured: List[int] = []

    async def _fake_bi_model(**kwargs: Any) -> Dict[str, Any]:
        captured.append(int(kwargs["phase1_max_calls"]))
        return {"final_message": "ok"}

    monkeypatch.setenv("MODEL_NAME", "gemini-3.8-flash")
    monkeypatch.delenv("PHASE1_MAX_CALLS", raising=False)
    monkeypatch.setattr(serve, "run_bi_model_agent", _fake_bi_model)

    sess = _FakeRemoteSession(limits={"agent_timeout_sec": 3600})
    assert asyncio.run(serve.solve(sess)) == "ok"
    assert captured == [6]

    monkeypatch.setenv("PHASE1_MAX_CALLS", "9")
    assert asyncio.run(serve.solve(sess)) == "ok"
    assert captured == [6, 9]
