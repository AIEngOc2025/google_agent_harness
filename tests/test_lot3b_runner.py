"""Offline unit tests for scripts/run_lot3b_by_discipline.py."""

import csv
import json
from pathlib import Path

import pytest

from scripts import run_lot3b_by_discipline as runner


def test_dev_set_partitions_into_4_disciplines_29_tasks() -> None:
    """
    @definition : Vérifie que eval/dev_set.yaml se découpe exactement en 4 spécialités (29 tâches uniques).
    @args/params : Aucun.
    @return : None
    """
    repo_root = Path(__file__).resolve().parents[1]
    by_disc = runner.load_tasks_by_discipline(repo_root / "eval" / "dev_set.yaml")
    counts = {k: len(v) for k, v in by_disc.items()}
    assert counts == {
        "structural": 4,
        "mechanical": 7,
        "electrical": 9,
        "civil": 9,
    }
    all_ids = [t["id"] for tasks in by_disc.values() for t in tasks]
    assert len(all_ids) == 29
    assert len(set(all_ids)) == 29


def test_resume_skips_already_measured_tasks() -> None:
    """
    @definition : Vérifie que select_tasks_to_run(resume=True) ignore uniquement les tâches déjà mesurées.
    @args/params : Aucun.
    @return : None
    """
    disc_tasks = [
        {"id": "t1", "grading": "checks"},
        {"id": "t2", "grading": "checks"},
        {"id": "t3", "grading": "checks-judge"},
    ]
    state = {
        "tasks": {
            "t1": {"measured": True, "score": 0.5},
            "t2": {"measured": False, "score": 0.0},
        }
    }
    assert runner.select_tasks_to_run(disc_tasks, state, "structural", resume=True) == ["t2", "t3"]
    assert runner.select_tasks_to_run(disc_tasks, state, "structural", resume=False) == ["t1", "t2", "t3"]


def test_ingest_results_and_export_metrics_csv(tmp_path: Path) -> None:
    """
    @definition : Vérifie la fusion partielle -> complète de results.json et le format du CSV exporté.
    @args/params : tmp_path (Path) répertoire temporaire pytest.
    @return : None
    """
    disc_tasks = [
        {"id": "s1", "grading": "checks"},
        {"id": "s2", "grading": "checks-judge"},
    ]
    all_tasks = {
        "structural": disc_tasks,
        "mechanical": [],
        "electrical": [],
        "civil": [],
    }
    state = {"format": 1, "frozen_harness_tree": "abc123", "disciplines": {}, "tasks": {}}

    # Run 1 partiel : seule s1 est mesurée
    run1 = tmp_path / "run1"
    run1.mkdir()
    (run1 / "results.json").write_text(
        json.dumps(
            {
                "tasks": [
                    {
                        "id": "s1",
                        "score": 0.75,
                        "reward": 0.75,
                        "measured": True,
                        "status": "done",
                        "seconds": 120.5,
                        "tokens": {"input": 1000, "output": 250},
                    },
                    {
                        "id": "s2",
                        "score": 0.0,
                        "reward": None,
                        "measured": False,
                        "status": "rate_limit",
                        "seconds": None,
                        "tokens": None,
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    runner.ingest_run_results(state, "structural", run1, disc_tasks)
    assert state["disciplines"]["structural"]["status"] == "partial"
    assert state["disciplines"]["structural"]["measured"] == 1
    assert state["tasks"]["s1"]["total_tokens"] == 1250

    # Run 2 de reprise : s2 mesurée (s1 non présente et doit être préservée)
    run2 = tmp_path / "run2"
    run2.mkdir()
    (run2 / "results.json").write_text(
        json.dumps(
            {
                "tasks": [
                    {
                        "id": "s2",
                        "score": 0.5,
                        "reward": 0.5,
                        "measured": True,
                        "status": "done",
                        "seconds": 210.0,
                        "tokens": {"input": 2000, "output": 400},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    runner.ingest_run_results(state, "structural", run2, disc_tasks)
    assert state["disciplines"]["structural"]["status"] == "done"
    assert state["disciplines"]["structural"]["measured"] == 2
    assert state["tasks"]["s1"]["score"] == 0.75

    # Export CSV compatible avec generate_writeup_figures.py --metrics-csv
    csv_path = tmp_path / "metrics.csv"
    runner.export_metrics_csv(state, all_tasks, csv_path)
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 2
    assert rows[0]["task_id"] == "s1"
    assert rows[0]["combined_score"] == "0.75"
    assert rows[0]["total_tokens"] == "1250"
    assert rows[1]["task_id"] == "s2"
    assert rows[1]["total_tokens"] == "2400"


def test_harness_tree_drift_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """
    @definition : Vérifie que check_preflight détecte une dérive de harness.tree sauf si --allow-tree-change.
    @args/params : tmp_path (Path), monkeypatch (MonkeyPatch).
    @return : None
    """
    env_file = tmp_path / "local.env"
    env_file.write_text(
        "MODEL_PROXY_URL=http://localhost:4000\nMODEL_PROXY_KEY=dummy\nHF_TOKEN=dummy\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("MODEL_PROXY_URL", raising=False)
    monkeypatch.delenv("MODEL_PROXY_KEY", raising=False)
    state = {"frozen_harness_tree": "deadbeef" * 8}
    tasks = [{"id": "s1", "grading": "checks"}]

    errs_blocked = runner.check_preflight(
        repo_root=tmp_path,
        discipline="structural",
        tasks=tasks,
        env_file=env_file,
        state=state,
        allow_tree_change=False,
        current_tree="cafebabe" * 8,
        free_gib_override=50.0,
        docker_ok_override=True,
        proxy_ok_override=True,
    )
    assert any("drift" in e.lower() for e in errs_blocked)

    errs_allowed = runner.check_preflight(
        repo_root=tmp_path,
        discipline="structural",
        tasks=tasks,
        env_file=env_file,
        state=state,
        allow_tree_change=True,
        current_tree="cafebabe" * 8,
        free_gib_override=50.0,
        docker_ok_override=True,
        proxy_ok_override=True,
    )
    assert errs_allowed == []


def test_cli_status_and_dry_run(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """
    @definition : Vérifie que --status et --dry-run s'exécutent proprement sans modifier le dépôt.
    @args/params : tmp_path (Path), capsys (CaptureFixture).
    @return : None
    """
    state_file = tmp_path / "state.json"
    rc_status = runner.main(["--status", "--state-file", str(state_file)])
    assert rc_status == 0
    out_status = capsys.readouterr().out
    assert "structural" in out_status
    assert "0/29" in out_status
    assert not state_file.exists()

    rc_dry = runner.main(["--discipline", "structural", "--dry-run", "--state-file", str(state_file)])
    assert rc_dry == 0
    out_dry = capsys.readouterr().out
    assert "Discipline: structural (4/4 tasks)" in out_dry
    assert "eor-review-corrections" in out_dry
    assert not state_file.exists()
