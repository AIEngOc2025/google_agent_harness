from pathlib import Path

from src.working_memory import WorkingMemory


def test_working_memory_persistence_and_isolation(tmp_path: Path) -> None:
    """
    @definition : Vérifie la persistance et l'isolation par workspace.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    ws_a = tmp_path / "run_a"
    ws_b = tmp_path / "run_b"
    ws_a.mkdir()
    ws_b.mkdir()

    mem_a = WorkingMemory(ws_a)
    mem_a.record_file("docs/spec.pdf")
    mem_a.set_fact("noise_limit_db", 42.4)
    mem_a.save()

    # Vérifie que run_b ne voit pas l'état de run_a
    mem_b = WorkingMemory(ws_b)
    mem_b.load()
    assert mem_b.data["inspected_files"] == []
    assert mem_b.data["extracted_facts"] == {}

    # Vérifie le rechargement dans run_a
    mem_a_reload = WorkingMemory(ws_a)
    mem_a_reload.load()
    assert mem_a_reload.data["inspected_files"] == ["docs/spec.pdf"]
    assert mem_a_reload.data["extracted_facts"]["noise_limit_db"] == 42.4


def test_working_memory_filters_obsolete_constraints(tmp_path: Path) -> None:
    """
    @definition : Vérifie le filtrage des contraintes CANCELLED/SUPERSEDED.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    mem = WorkingMemory(tmp_path)
    assert mem.add_constraint("Noise <= 42.4 dB(A)") is True
    assert mem.add_constraint("Noise <= 45.0 dB(A) [CANCELLED]") is False
    assert mem.add_constraint("Old setback 5m (SUPERSEDED)") is False
    assert len(mem.data["active_constraints"]) == 1


def test_working_memory_caps_attempts_and_formats_summary(
    tmp_path: Path,
) -> None:
    """
    @definition : Vérifie le plafonnement des essais et le formatage du résumé.
    @args/params : tmp_path (Path) - répertoire temporaire pytest.
    @return : None.
    """
    mem = WorkingMemory(tmp_path)
    for idx in range(15):
        mem.record_attempt(idx + 1, "solve.py", "REJECTED", f"err {idx + 1}")
    assert len(mem.data["attempts"]) == 10
    assert mem.data["attempts"][0]["step"] == 6

    summary = mem.to_prompt_summary()
    assert "[WORKING_MEMORY" in summary
    assert "solve.py -> REJECTED: err 15" in summary
