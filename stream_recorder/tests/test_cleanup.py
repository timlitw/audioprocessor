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


def test_custom_instructions_replace_the_default(monkeypatch):
    asked = fake_claude(monkeypatch)
    cleanup.tidy("x", "", "key")
    assert asked[0]["system"] == cleanup.DEFAULT_INSTRUCTIONS
    cleanup.tidy("x", "", "key", "Be brief.")
    assert asked[1]["system"] == "Be brief."
    cleanup.tidy("x", "", "key", "   ")
    assert asked[2]["system"] == cleanup.DEFAULT_INSTRUCTIONS


def test_corrections_go_before_the_transcript(monkeypatch):
    asked = fake_claude(monkeypatch)
    fixes = [{"heard": "old heard", "corrected": "Old fixed."}]
    cleanup.tidy("new heard", "notes", "key", "", fixes)
    request = asked[0]["messages"][0]["content"]
    assert request.index("notes") < request.index("Old fixed.") < request.index("new heard")
    assert "never copy" in request
    cleanup.tidy("new heard", "", "key")
    assert "past_corrections" not in asked[1]["messages"][0]["content"]


def test_only_the_last_few_corrections_are_used():
    for n in range(8):
        cleanup.add_correction(f"heard {n}", "claude", f"fixed {n}")
    recent = cleanup.recent_corrections()
    assert [c["corrected"] for c in recent] == [f"fixed {n}" for n in range(3, 8)]
    assert len(cleanup.load_corrections()) == 8


def test_a_damaged_corrections_file_is_ignored():
    import os
    os.makedirs(os.path.dirname(cleanup.corrections_path()), exist_ok=True)
    with open(cleanup.corrections_path(), "w") as fh:
        fh.write("not json")
    assert cleanup.load_corrections() == []
