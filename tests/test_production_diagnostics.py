from scripts.production_diagnostics import classify, numbers, read_int

def test_exit_classification():
    assert classify(137, {}) == "SIGKILL_UNCONFIRMED"
    assert classify(137, {"OOMKilled": True}) == "OOM_EVIDENCE"
    assert classify(137, {}, True) == "OOM_EVIDENCE"
    assert classify(143, {}) == "SIGTERM"
    assert classify(0, {}) == "EXIT_OK"
    assert classify(1, {}) == "NONZERO_EXIT"

def test_numeric_only(tmp_path):
    p = tmp_path / "mem"
    p.write_text("MemTotal: 15983 kB\nMemAvailable: 500 kB\nOther: hidden\n")
    assert numbers(p, {"MemTotal", "MemAvailable"}) == {"MemTotal": 15983, "MemAvailable": 500}
    p.write_text("oom 2\noom_kill 1\n")
    assert numbers(p, {"oom_kill"}) == {"oom_kill": 1}
    p.write_text("max")
    assert read_int(p) is None
    assert numbers(tmp_path / "missing", {"oom_kill"}) == {}
