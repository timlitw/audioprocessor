import json

import pytest

from core.transcript import find_section, find_words


@pytest.fixture
def transcript(tmp_path):
    spoken = "Good morning. We have a few Announcements, then the fellowship meal. One announcement more"
    words = [{"word": w, "start": float(i), "end": i + 0.5}
             for i, w in enumerate(spoken.split())]
    path = tmp_path / "t.json"
    # A phrase can fall across two segments.
    path.write_text(json.dumps({"segments": [{"words": words[:10]}, {"words": words[10:]}]}))
    return str(path)


@pytest.mark.parametrize("listen_for, times", [
    ("announcement", [6, 12]),
    ("ANNOUNCEMENT", [6, 12]),
    ("fellowship meal", [9]),
    ("announcement, good morning", [0, 6, 12]),
    ("nounce", []),
    ("potluck", []),
    (" , ", []),
])
def test_find_words(transcript, listen_for, times):
    assert [at for at, _ in find_words(transcript, listen_for)] == times


def test_context_surrounds_the_word(transcript):
    assert "few Announcements, then" in find_words(transcript, "announcement")[0][1]


def section(tmp_path, spoken, end_at="liberty for opening", gap=1.0):
    words = [{"word": w, "start": i * gap, "end": i * gap + 0.5}
             for i, w in enumerate(spoken.split())]
    path = tmp_path / "s.json"
    path.write_text(json.dumps({"segments": [{"words": words}]}))
    return find_section(str(path), "announcement", end_at)


def test_section_runs_from_sentence_to_ending_phrase(tmp_path):
    found = section(tmp_path, "Let's close with 154. Welcome. For announcements, potluck. "
                              "There is liberty for opening after that. Let's sing number 7.")
    assert found.text == ("For announcements, potluck. There is liberty for opening after that.")
    assert found.end_found


@pytest.mark.parametrize("song", [
    "Let's open with 366.", "Let's sing number seven out of the Christian hymnal.",
    "Turn to page 12.", "Song number 45.", "Let's start with 12.",
])
def test_song_ends_it_when_the_phrase_is_not_said(tmp_path, song):
    found = section(tmp_path, f"Any announcements? Potluck today. {song} More.")
    assert (found.text, found.end_found) == ("Any announcements? Potluck today.", True)


@pytest.mark.parametrize("notice", [
    "Sing this evening, everyone welcome, 615.", "Let's start at 6:30 tonight.",
    "Let's start at 615.",
    "Let's open the hall at 630pm.", "Call number 555 for rides.", "See page 2 of the bulletin.",
])
def test_other_numbers_do_not_end_it(tmp_path, notice):
    found = section(tmp_path, f"Any announcements? {notice} Liberty for opening.")
    assert notice in found.text


def test_no_ending_takes_five_minutes_and_says_so(tmp_path):
    found = section(tmp_path, "Announcements: " + "word " * 900)
    assert not found.end_found
    assert 299 <= found.end <= 301


def test_word_never_said(tmp_path):
    assert section(tmp_path, "Good morning.") is None


def test_missing_punctuation_does_not_run_on(tmp_path):
    found = section(tmp_path, "word " * 100 + "announcements liberty for opening " + "word " * 100)
    assert len(found.text.split()) <= 25 + 4 + 25
