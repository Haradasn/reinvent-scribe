import time

from tests.test_history_slack import LLM, make, record


def _wait(c, timeout=5.0):
    end = time.monotonic() + timeout
    while c.get("/api/status").json()["hq_pending"] and time.monotonic() < end:
        time.sleep(0.02)


def test_restart_redoes_missing_hq_and_summary(tmp_path):
    with make(tmp_path, LLM("要約")) as c:
        date, dirname = record(c, "A").split("/")[-2:]
    d = tmp_path / date / dirname
    (d / "transcript_hq.md").unlink()  # as if the app stopped mid-way
    (d / "summary.md").unlink(missing_ok=True)

    with make(tmp_path, LLM("全文の要約")) as c:
        _wait(c)
        assert (d / "transcript_hq.md").exists()
        end = time.monotonic() + 5
        while not (d / "summary.md").exists() and time.monotonic() < end:
            time.sleep(0.02)
    assert (d / "summary.md").read_text(encoding="utf-8") == "全文の要約"


def test_restart_leaves_finished_recordings_alone(tmp_path):
    with make(tmp_path, LLM()) as c:
        date, dirname = record(c, "A").split("/")[-2:]
    hq = tmp_path / date / dirname / "transcript_hq.md"
    before = hq.stat().st_mtime_ns
    with make(tmp_path, LLM()) as c:
        _wait(c)
        assert c.get("/api/status").json()["hq_pending"] == []
    assert hq.stat().st_mtime_ns == before
