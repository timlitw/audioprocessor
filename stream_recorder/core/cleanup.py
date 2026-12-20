"""Has Claude keep only the announcements from what the computer heard."""

import json
import os
from datetime import datetime

import anthropic

from core.job import store_path

MODEL = "claude-opus-5-5"
NOTHING = "No announcements were given."
EXAMPLES = 5        # how many past corrections Claude sees each time

DEFAULT_INSTRUCTIONS = f"""\
You tidy up church announcements so they can be sent to the congregation as a short text
message. You get what a computer wrote down while someone spoke at the microphone. It
includes thinking out loud, small talk, false starts and mistakes the computer made.

Write only the announcements, one short plain sentence per line, in the order they were
given. Remarks from the audience count when the speaker took them up.
Say only what was said. Don't add, guess or fill in anything: no days, times, places or
names that weren't spoken. Keep names, dates, times and numbers as written, unless the
congregation's notes say how the computer usually gets one wrong.
Leave out the words that hand over to the next part of the service, and the song being
given out.
Plain text only: no bullets, headings, greetings or comments of your own.
If nothing was announced, write exactly: {NOTHING}"""


class CleanupError(Exception):
    """The text couldn't be tidied up. The text says why."""


def tidy(heard: str, notes: str, key: str, instructions: str = "",
         corrections: list[dict] = ()) -> str:
    """The announcements in `heard`, written plainly. Blocks for a few seconds.

    Blank `instructions` means the default ones. `corrections` come from
    `recent_corrections`.
    """
    parts = []
    if notes.strip():
        parts.append(f"<congregation_notes>\n{notes.strip()}\n</congregation_notes>")
    if corrections:
        examples = "\n".join(
            f"<example>\n<heard>\n{c['heard']}\n</heard>\n"
            f"<wanted>\n{c['corrected']}\n</wanted>\n</example>"
            for c in corrections
        )
        parts.append(
            "<past_corrections>\nEarlier weeks, and how this congregation corrected "
            "the tidied version. Follow their style and wording. They are about other "
            "weeks, so never copy an announcement from them.\n"
            f"{examples}\n</past_corrections>"
        )
    parts.append(f"<transcript>\n{heard}\n</transcript>")
    request = "\n\n".join(parts)

    client = anthropic.Anthropic(api_key=key, timeout=30, max_retries=1)
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            output_config={"effort": "low"},
            system=instructions.strip() or DEFAULT_INSTRUCTIONS,
            messages=[{"role": "user", "content": request}],
        )
    except anthropic.AuthenticationError as exc:
        raise CleanupError(
            "The Claude API key was refused. Check it in Message Settings."
        ) from exc
    except anthropic.APIStatusError as exc:
        if "credit balance" in str(exc).lower():
            raise CleanupError(
                "The Claude account is out of credit. Add some at console.anthropic.com."
            ) from exc
        raise CleanupError(f"Claude gave an error: {exc.message}") from exc
    except anthropic.APIConnectionError as exc:
        raise CleanupError("Could not reach Claude. Check the internet connection.") from exc

    if response.stop_reason == "refusal":
        raise CleanupError("Claude declined to tidy this one.")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    if response.stop_reason == "max_tokens" or not text:
        raise CleanupError("Claude's answer was cut off.")
    return text


# ---------------------------------------------------------------- corrections


def corrections_path() -> str:
    return os.path.join(os.path.dirname(store_path()), "corrections.json")


def load_corrections() -> list[dict]:
    """Every saved correction, oldest first."""
    try:
        with open(corrections_path(), encoding="utf-8") as fh:
            return [c for c in json.load(fh) if c.get("heard") and c.get("corrected")]
    except (OSError, ValueError, AttributeError, TypeError):
        return []


def save_corrections(corrections: list[dict]) -> None:
    path = corrections_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(corrections, fh, indent=2)
    os.replace(path + ".tmp", path)


def add_correction(heard: str, claude: str, corrected: str) -> None:
    corrections = load_corrections()
    corrections.append({
        "heard": heard, "claude": claude, "corrected": corrected.strip(),
        "saved": datetime.now().isoformat(timespec="minutes"),
    })
    save_corrections(corrections)


def recent_corrections() -> list[dict]:
    """The ones Claude is shown, oldest first."""
    return load_corrections()[-EXAMPLES:]
