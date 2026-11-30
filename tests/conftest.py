import pytest


@pytest.fixture(autouse=True)
def _mains_power(monkeypatch):
    # HQ transcription waits for mains power; tests must not depend on the laptop's
    monkeypatch.setattr("reinvent_scribe.power.on_ac_power", lambda: True)
