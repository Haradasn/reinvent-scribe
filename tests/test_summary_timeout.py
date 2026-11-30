from fastapi.testclient import TestClient

from reinvent_scribe import server
from reinvent_scribe.config import Settings
from tests.test_server import FakeMic, FakeTranscriber, fake_transcribe_file


def test_rolling_summary_uses_the_long_timeout_client(tmp_path, monkeypatch):
    made, used = [], []

    class Client:
        def __init__(self, settings, timeout=10.0):
            self.timeout, self.last_error = timeout, None
            made.append(self)

        def available(self):
            return False

    class Spy:
        def __init__(self, llm, interval):
            used.append(llm)
            self.current = ""

        def add(self, text):
            pass

        def due(self):
            return False

        def summarize(self):
            return None

    monkeypatch.setattr(server, "LLMClient", Client)
    monkeypatch.setattr(server, "RollingSummarizer", Spy)
    app = server.create_app(settings=Settings(data_dir=tmp_path), mic_factory=FakeMic,
                            transcriber_factory=FakeTranscriber,
                            transcribe_file_fn=fake_transcribe_file,
                            model_name="x", streamer_factory=None)
    with TestClient(app) as c:
        c.post("/api/sessions", json={"session_id": "T", "title": "t"})
        c.post("/api/sessions/stop")
    assert used and used[0].timeout >= 60
