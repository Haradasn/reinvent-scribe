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


def test_unfinished_recording_is_closed_at_startup(tmp_path):
    import json, wave
    from fastapi.testclient import TestClient
    from reinvent_scribe.config import Settings
    from reinvent_scribe.server import create_app
    from tests.test_server import FakeLLM, FakeMic, FakeTranscriber, fake_transcribe_file
    d = tmp_path / "2026-12-01" / "1201_1402_X"
    d.mkdir(parents=True)
    with wave.open(str(d / "audio.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"\0\0" * 16000 * 90)
    (d / "meta.json").write_text(json.dumps({
        "id": "X", "title": "t", "started_at": "2026-12-01T14:02:00", "ended_at": None}))
    app = create_app(settings=Settings(data_dir=tmp_path), mic_factory=FakeMic,
                     transcriber_factory=FakeTranscriber,
                     transcribe_file_fn=fake_transcribe_file, llm=FakeLLM(),
                     model_name="x", streamer_factory=None)
    with TestClient(app):
        meta = json.loads((d / "meta.json").read_text())
    assert meta["ended_at"] == "2026-12-01T14:03:30"


def test_whole_summary_skipped_offline_is_made_later(tmp_path):
    import json
    from fastapi.testclient import TestClient
    from reinvent_scribe.config import Settings
    from reinvent_scribe.server import create_app
    from tests.test_hq_power import _until
    from tests.test_history_slack import LLM
    from tests.test_server import FakeMic, FakeTranscriber, fake_transcribe_file
    d = tmp_path / "2026-12-02" / "1202_0908_K"
    d.mkdir(parents=True)
    (d / "audio.wav").write_bytes(b"")
    (d / "meta.json").write_text(json.dumps({
        "id": "K", "title": "t", "started_at": "2026-12-02T09:08:00",
        "ended_at": "2026-12-02T10:30:00"}))
    (d / "transcript_hq.md").write_text("[00:00:00] hello", encoding="utf-8")
    app = create_app(settings=Settings(data_dir=tmp_path), mic_factory=FakeMic,
                     transcriber_factory=FakeTranscriber,
                     transcribe_file_fn=fake_transcribe_file, llm=LLM("全体の要約"),
                     model_name="x", streamer_factory=None)
    with TestClient(app):
        assert _until(lambda: (d / "summary.md").exists())
    assert "全体の要約" in (d / "summary.md").read_text(encoding="utf-8")
