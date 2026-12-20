"""Has Claude keep only the announcements from what the computer heard."""

import anthropic

MODEL = "claude-opus-5-5"
NOTHING = "No announcements were given."

_INSTRUCTIONS = f"""\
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


def tidy(heard: str, notes: str, key: str) -> str:
    """The announcements in `heard`, written plainly. Blocks for a few seconds."""
    request = f"<transcript>\n{heard}\n</transcript>"
    if notes.strip():
        request = f"<congregation_notes>\n{notes.strip()}\n</congregation_notes>\n\n" + request

    client = anthropic.Anthropic(api_key=key, timeout=30, max_retries=1)
    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4000,
            output_config={"effort": "low"},
            system=_INSTRUCTIONS,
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
