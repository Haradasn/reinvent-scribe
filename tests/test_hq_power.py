import time

from fastapi.testclient import TestClient

from reinvent_scribe import server
from reinvent_scribe.config import Settings
from tests.test_history_slack import LLM
from tests.test_server import FakeMic, FakeTranscriber


def _app(tmp_path, transcribe):
    return TestClient(server.create_app(
        settings=Settings(data_dir=tmp_path), mic_factory=FakeMic,
        transcriber_factory=FakeTranscriber, transcribe_file_fn=transcribe,
        llm=LLM("要約"), model_name="x", streamer_factory=None))


def _until(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while not cond() and time.monotonic() < end:
        time.sleep(0.02)
    return cond()


def _row(c, dirname):
    return next(s for s in c.get("/api/recordings").json()["sessions"] if s["dirname"] == dirname)


def _rec(c):
    r = c.post("/api/sessions", json={"session_id": "B", "title": "T"}).json()
    c.post("/api/sessions/stop")
    return r["date"], r["dirname"]


def test_on_battery_waits_and_make_now_runs_it(tmp_path, monkeypatch):
    monkeypatch.setattr("reinvent_scribe.power.on_ac_power", lambda: False)
    done = []

    def transcribe(path, initial_prompt="", progress=None):
        progress(0.5)
        done.append(path)
        return [(0.0, "hq")]

    with _app(tmp_path, transcribe) as c:
        date, dirname = _rec(c)
        assert _until(lambda: _row(c, dirname)["hq_state"]["state"] == "waiting")
        time.sleep(0.2)
        assert not done and c.get("/api/status").json()["on_ac_power"] is False

        assert c.post(f"/api/sessions/{date}/{dirname}/hq").json() == {"ok": True}
        assert _until(lambda: _row(c, dirname)["hq"])
        assert c.post(f"/api/sessions/{date}/{dirname}/hq").status_code == 409


def test_unplugging_pauses_an_automatic_run(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "POWER_CHECK_SEC", 0)
    plugged = {"on": True}
    monkeypatch.setattr("reinvent_scribe.power.on_ac_power", lambda: plugged["on"])

    def transcribe(path, initial_prompt="", progress=None):
        plugged["on"] = False  # cable pulled mid-way
        progress(0.3)
        return [(0.0, "never saved")]

    with _app(tmp_path, transcribe) as c:
        date, dirname = _rec(c)
        assert _until(lambda: _row(c, dirname)["hq_state"]["state"] == "waiting")
        assert not (tmp_path / date / dirname / "transcript_hq.md").exists()
