"""Finds words in a finished recording, using Transcription Studio's output."""

import json
import os
import re
import sys
from dataclasses import dataclass

_CONTEXT_WORDS = 8

# Whisper sometimes leaves out punctuation, so a "sentence" can run on forever.
_MAX_SENTENCE_WORDS = 25

# How much to take when nothing marks the end.
_FALLBACK_SECONDS = 300

_NUMBER = (
    r"(?:(?<![\d:])\d{1,3}(?![\d:])|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty"
    r"|fifty|sixty|seventy|eighty|ninety|hundred)\b"
)

# A song being given out: "let's open with 366", "turn to page 12". A number by
# itself doesn't count - Whisper writes 6:15 in the evening as "615".
_SONG = re.compile(
    r"\b(?:let'?s|let us)\s+(?:all\s+|stand and\s+)?(?:sing|open|close|turn|(?:start|begin) with)\b"
    rf"[^.?!]{{0,40}}?\b{_NUMBER}"
    rf"|\bturn (?:to|in)\b[^.?!]{{0,40}}?\b(?:number|page|song)\s+{_NUMBER}"
    rf"|\bsong number\s+{_NUMBER}",
    re.IGNORECASE,
)


@dataclass
class Section:
    start: float
    end: float
    text: str
    end_found: bool


def transcript_path(recording: str) -> str:
    """Where Transcription Studio saves the project for this recording."""
    return os.path.splitext(recording)[0] + ".json"


def error_path(recording: str) -> str:
    """Where a failed background transcription leaves its reason."""
    return os.path.splitext(recording)[0] + ".error.txt"


def studio_command() -> list[str] | None:
    """The command that runs Transcription Studio, or None if it isn't here."""
    if getattr(sys, "frozen", False):
        apps = os.path.dirname(os.path.dirname(sys.executable))
        program_files = os.environ.get("ProgramFiles", "")
        for folder in (apps, os.path.join(program_files, "AudioProcessor")):
            exe = os.path.join(folder, "TranscriptionStudio", "TranscriptionStudio.exe")
            if os.path.exists(exe):
                return [exe]
        return None

    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    script = os.path.join(repo, "transcription_studio", "main.py")
    return [sys.executable, script] if os.path.exists(script) else None


def find_words(path: str, listen_for: str) -> list[tuple[float, str]]:
    """Every place a comma-separated word or phrase is said: (seconds, context).

    Case and punctuation are ignored, and the last word may have an ending, so
    "announcement" also finds "Announcements,".
    """
    words = _load_words(path)
    return [
        (
            words[first]["start"],
            " ".join(
                w["word"]
                for w in words[max(0, first - _CONTEXT_WORDS):first + _CONTEXT_WORDS + 1]
            ),
        )
        for first, _last in _find_phrases(words, listen_for)
    ]


def find_section(path: str, listen_for: str, end_at: str) -> Section | None:
    """What was said from the first `listen_for` to the next `end_at`.

    A song being given out also ends it, whichever comes first. Returns None if
    `listen_for` was never said.
    """
    words = _load_words(path)
    starts = _find_phrases(words, listen_for)
    if not starts:
        return None

    first, after = starts[0][0], starts[0][1] + 1
    earliest = max(0, first - _MAX_SENTENCE_WORDS)
    while first > earliest and not _ends_sentence(words[first - 1]):
        first -= 1

    ends = []
    phrase = next((last for at, last in _find_phrases(words, end_at) if at >= after), None)
    if phrase is not None:
        # Finish the sentence the ending phrase is in.
        latest = min(len(words) - 1, phrase + _MAX_SENTENCE_WORDS)
        while phrase < latest and not _ends_sentence(words[phrase]):
            phrase += 1
        ends.append(phrase)
    song = _find_song(words, after)
    if song is not None:
        ends.append(song - 1)

    if ends:
        last = min(ends)
    else:
        limit = words[first]["start"] + _FALLBACK_SECONDS
        last = max(i for i, w in enumerate(words) if i == after - 1 or w["start"] <= limit)

    return Section(
        start=words[first]["start"],
        end=words[last]["end"],
        text=" ".join(w["word"] for w in words[first:last + 1]),
        end_found=bool(ends),
    )


def _load_words(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        segments = json.load(fh).get("segments", [])
    return [w for segment in segments for w in segment.get("words", [])]


def _find_phrases(words: list[dict], phrases: str) -> list[tuple[int, int]]:
    """(first, last) word index of each match, in spoken order."""
    spoken = [_plain(w["word"]) for w in words]
    hits = set()
    for phrase in phrases.split(","):
        wanted = [p for p in map(_plain, phrase.split()) if p]
        if not wanted:
            continue
        for i in range(len(spoken) - len(wanted) + 1):
            last = i + len(wanted) - 1
            if spoken[i:last] == wanted[:-1] and spoken[last].startswith(wanted[-1]):
                hits.add((i, last))
    return sorted(hits)


def _find_song(words: list[dict], after: int) -> int | None:
    """Index of the first word of the next song announcement."""
    text = " ".join(w["word"] for w in words[after:])
    match = _SONG.search(text)
    return after + text[:match.start()].count(" ") if match else None


def _ends_sentence(word: dict) -> bool:
    return word["word"].endswith((".", "?", "!"))


def _plain(word: str) -> str:
    return re.sub(r"\W", "", word).lower()
