"""Run from inside stream_recorder/ - its packages share names with the main app's."""

import os
import sys

import pytest

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def own_queue(tmp_path, monkeypatch):
    """Never touch the real saved recordings."""
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))


@pytest.fixture(autouse=True)
def own_secrets(monkeypatch):
    """Never touch the real saved passwords, or the real Telegram."""
    saved = {}
    monkeypatch.setattr("keyring.get_password", lambda service, name: saved.get(name))
    monkeypatch.setattr(
        "keyring.set_password", lambda service, name, value: saved.update({name: value})
    )
    monkeypatch.setattr("keyring.delete_password", lambda service, name: saved.pop(name))
    monkeypatch.setattr("core.messages._TELEGRAM_API", "http://127.0.0.1:9")
    return saved
