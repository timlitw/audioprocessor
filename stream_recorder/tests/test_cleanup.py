"""Asking Claude to tidy up, with a stand-in for Claude."""

from types import SimpleNamespace

import pytest

from core import cleanup
from core.cleanup import CleanupError


def fake_claude(monkeypatch, stop_reason="end_turn", text="Potluck today."):
    asked = []

    class Messages:
        def create(self, **request):
            asked.append(request)
            return SimpleNamespace(
                stop_reason=stop_reason,
                content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
            )

    monkeypatch.setattr(
        cleanup.anthropic, "Anthropic", lambda **kw: SimpleNamespace(messages=Messages())
    )
    return asked


def test_sends_the_notes_and_transcript(monkeypatch):
    asked = fake_claude(monkeypatch)
    assert cleanup.tidy("oh, potluck", "CE is our evening service.", "key") == "Potluck today."
    request = asked[0]["messages"][0]["content"]
    assert "CE is our evening service." in request and "oh, potluck" in request
    assert asked[0]["model"] == cleanup.MODEL


def test_no_notes_sends_no_notes(monkeypatch):
    asked = fake_claude(monkeypatch)
    cleanup.tidy("oh, potluck", "  ", "key")
    assert "congregation_notes" not in asked[0]["messages"][0]["content"]


@pytest.mark.parametrize("stop_reason, text", [("refusal", ""), ("max_tokens", "Pot"),
                                               ("end_turn", "  ")])
def test_unusable_answer_is_an_error(monkeypatch, stop_reason, text):
    fake_claude(monkeypatch, stop_reason, text)
    with pytest.raises(CleanupError):
        cleanup.tidy("oh, potluck", "", "key")
