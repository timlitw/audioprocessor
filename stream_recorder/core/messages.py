"""Sends text by email or Telegram, and remembers how."""

import json
import os
import smtplib
import ssl
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

import keyring
from keyring.errors import KeyringError

from core.job import Job, store_path
from core.recorder import clock
from core.transcript import Section

EMAIL = "email"
TELEGRAM = "telegram"

# Names under which Windows keeps the two secrets. They are never in a file.
_KEYRING_SERVICE = "StreamRecorder"
EMAIL_PASSWORD = "email password"
BOT_TOKEN = "telegram bot token"
CLAUDE_KEY = "Claude API key"

_TELEGRAM_API = "https://api.telegram.org"
_TELEGRAM_LIMIT = 4096
_BATCH = 100
_TIMEOUT = 30


class SendError(Exception):
    """A message wasn't sent. The text says what to do about it."""


@dataclass
class Settings:
    smtp_server: str = ""
    smtp_port: int = 587
    email_address: str = ""
    bot_name: str = ""
    chats: dict[str, str] = field(default_factory=dict)     # chat id -> name
    tidy_notes: str = ""            # told to Claude each time, e.g. words it gets wrong
    word_for_word: bool = True      # also send what the computer heard
    tidy_prompt: str = ""           # Claude's instructions; blank means the default


def settings_path() -> str:
    return os.path.join(os.path.dirname(store_path()), "messages.json")


def load_settings() -> Settings:
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            raw = json.load(fh)
        return Settings(**{k: v for k, v in raw.items() if k in Settings.__dataclass_fields__})
    except (OSError, ValueError, AttributeError):
        return Settings()


def save_settings(settings: Settings) -> None:
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(asdict(settings), fh, indent=2)
    os.replace(path + ".tmp", path)


def load_secret(name: str) -> str:
    try:
        return keyring.get_password(_KEYRING_SERVICE, name) or ""
    except KeyringError as exc:
        raise SendError(f"Could not read the saved {name}: {exc}") from exc


def save_secret(name: str, value: str) -> None:
    try:
        if value:
            keyring.set_password(_KEYRING_SERVICE, name, value)
        elif keyring.get_password(_KEYRING_SERVICE, name) is not None:
            keyring.delete_password(_KEYRING_SERVICE, name)
    except KeyringError as exc:
        raise SendError(f"Could not save the {name}: {exc}") from exc


# ------------------------------------------------------------- what gets sent


def compose(
    job: Job, section: Section | None, problem: str = "",
    tidied: str = "", tidy_problem: str = "", word_for_word: bool = True,
    corrected: bool = False,
) -> tuple[str, str]:
    """The (subject, text) for a job's last recording.

    With no section, `problem` says why there is nothing to send. `tidied` is
    Claude's version of the section; `tidy_problem` says why there isn't one.
    """
    name = job.display_name()
    when = ""
    if job.recorded_at:
        moment = datetime.fromisoformat(job.recorded_at)
        when = f"{moment:%A, %B} {moment.day}, {moment.year}"
    subject = f"{name} - {when}" if when else name
    heading = f"{name}\n{when}" if when else name

    if section is None:
        return f"{subject} - nothing to send", f"{heading}\n\n{problem}\n"

    notes = []
    if not section.end_found:
        notes.append("No ending was heard, so this may run too long or stop too soon.")
    if tidy_problem:
        notes.append(f"Not tidied up: {tidy_problem}")
    if corrected:
        subject = f"Corrected: {subject}"
        notes.append("This replaces the earlier message, corrected by hand.")
    else:
        notes.append(
            "Tidied up by Claude, an AI, from what a computer wrote down, so names and "
            "numbers may be wrong." if tidied else
            "Written down automatically by a computer, so names and numbers may be wrong."
        )
    notes.append(
        f"Heard from {clock(section.start)} to {clock(section.end)} in "
        f"{os.path.basename(job.output_path)}."
    )
    body = section.text
    if tidied:
        body = tidied
        if word_for_word:
            body += f"\n\nWord for word, as the computer heard it:\n{section.text}"
    return subject, f"{heading}\n\n{body}\n\n" + "\n".join(notes) + "\n"


def outgoing(job: Job, subject: str, text: str, settings: Settings) -> list[dict]:
    """One entry for each separate message, so each is sent and retried alone."""
    entries = [
        {"kind": EMAIL, "to": to, "name": to, "subject": subject, "text": text}
        for to in addresses(job.email_to)
    ]
    for chat_id in job.telegram_to:
        entries += [
            {"kind": TELEGRAM, "to": chat_id, "name": settings.chats.get(chat_id, chat_id),
             "subject": "", "text": piece}
            for piece in split_text(text.strip())
        ]
    return [{**entry, "id": uuid.uuid4().hex, "error": ""} for entry in entries]


def readdress(job: Job, old_email_to: str) -> None:
    """Apply a change of recipients to messages that haven't been sent.

    Fixing a mistyped address has to redirect what was stuck, without sending
    again to everyone else.
    """
    new = addresses(job.email_to)
    added = [to for to in new if to not in addresses(old_email_to)]
    kept, stuck = [], []
    for entry in job.outbox:
        wanted = new if entry["kind"] == EMAIL else job.telegram_to
        (kept if entry["to"] in wanted else stuck).append(entry)

    texts = dict.fromkeys((e["subject"], e["text"]) for e in stuck if e["kind"] == EMAIL)
    for subject, text in texts:
        kept += [
            {"kind": EMAIL, "to": to, "name": to, "subject": subject, "text": text,
             "id": uuid.uuid4().hex, "error": "The address was changed."}
            for to in added
        ]
    job.outbox = kept


def send(entry: dict) -> None:
    """Send one entry from `outgoing`. Blocks, so call it off the main thread."""
    if entry["kind"] == EMAIL:
        send_email(load_settings(), load_secret(EMAIL_PASSWORD), entry["to"],
                   entry["subject"], entry["text"])
    else:
        send_telegram(load_secret(BOT_TOKEN), entry["to"], entry["text"])


# ---------------------------------------------------------------------- email


def addresses(text: str) -> list[str]:
    """The addresses in a comma- or semicolon-separated list, without repeats."""
    parts = (part.strip() for part in text.replace(";", ",").split(","))
    return list(dict.fromkeys(part for part in parts if part))


def valid_address(address: str) -> bool:
    name, _, domain = address.rpartition("@")
    return bool(name) and "." in domain.strip(".") and address.isascii() and not any(
        c.isspace() or c in "<>@" for c in name + domain
    )


def send_email(settings: Settings, password: str, to: str, subject: str, text: str) -> None:
    server, sender = settings.smtp_server.strip(), settings.email_address.strip()
    if not server or not sender:
        raise SendError("Email isn't set up yet. Open Message Settings.")

    message = EmailMessage()
    message["Subject"] = " ".join(subject.split())
    message["From"] = sender
    message["To"] = to
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain=sender.rpartition("@")[2])
    message.set_content(text)

    # Google shows its app password in groups of four; the spaces aren't part of it.
    if server.lower() == "smtp.gmail.com":
        password = "".join(password.split())

    context = ssl.create_default_context()
    try:
        if settings.smtp_port == 465:
            smtp = smtplib.SMTP_SSL(server, 465, timeout=_TIMEOUT, context=context)
        else:
            smtp = smtplib.SMTP(server, settings.smtp_port, timeout=_TIMEOUT)
        try:
            if settings.smtp_port != 465:
                smtp.ehlo()
                if smtp.has_extn("starttls"):
                    smtp.starttls(context=context)
                elif password:
                    raise SendError(
                        "The mail server doesn't offer a secure connection on port "
                        f"{settings.smtp_port}, so the password was not sent. Try port 465."
                    )
            if password:
                smtp.login(sender, password)
            smtp.send_message(message)
        finally:
            # Not quit(): an error while saying goodbye would look like a failed
            # send, and trying again would send it twice.
            smtp.close()
    except (OSError, UnicodeError, smtplib.SMTPException) as exc:
        raise SendError(_email_problem(exc, settings)) from exc


def _email_problem(exc: Exception, settings: Settings) -> str:
    server = settings.smtp_server.strip()
    if isinstance(exc, (smtplib.SMTPAuthenticationError, UnicodeError)):
        if server.lower().endswith(("outlook.com", "hotmail.com", "live.com")):
            return ("Outlook.com and Hotmail don't allow programs like this one to sign in "
                    "with a password. Use a Gmail or other account to send from.")
        return ("The mail server refused the email address or password. Gmail and Yahoo "
                "need an app password, not your normal one - see Help.")
    if isinstance(exc, smtplib.SMTPNotSupportedError):
        return "This mail server doesn't take a password here. Try port 465 or 587."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the address it was going to. Check its spelling."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return ("The mail server won't send from this address. Check the address, and that "
                "a password is filled in.")
    if isinstance(exc, smtplib.SMTPResponseException):
        detail = exc.smtp_error
        if isinstance(detail, bytes):
            detail = detail.decode("utf-8", "replace")
        return f"The mail server said: {detail}"
    if isinstance(exc, ssl.SSLError):
        return f"No secure connection to {server}. Check the server name, or try port 465 or 587."
    return (f"Could not reach {server} on port {settings.smtp_port}. Check the server name, "
            "the port and your internet connection.")


# ------------------------------------------------------------------- Telegram


def send_telegram(token: str, chat_id: str, text: str) -> None:
    if not token:
        raise SendError("Telegram isn't set up yet. Open Message Settings.")
    _telegram(token, "sendMessage", {"chat_id": int(chat_id), "text": text})


def bot_name(token: str) -> str:
    return _telegram(token, "getMe", {})["username"]


def find_chats(token: str) -> dict[str, str]:
    """People and groups who contacted the bot in the last day.

    Telegram forgets a batch once a later one is asked for, so a batch is only
    moved past when it's full. The rest can still be found again.
    """
    chats = {}
    offset = 0
    while True:
        updates = _telegram(
            token, "getUpdates", {"offset": offset, "limit": _BATCH, "timeout": 0}
        )
        for update in updates:
            offset = update["update_id"] + 1
            for kind in ("message", "channel_post", "my_chat_member"):
                event = update.get(kind, {})
                if "chat" not in event:
                    continue
                chat_id = str(event["chat"]["id"])
                if event.get("new_chat_member", {}).get("status") in ("left", "kicked"):
                    chats.pop(chat_id, None)        # they removed or blocked the bot
                else:
                    chats[chat_id] = _chat_name(event["chat"])
        if len(updates) < _BATCH:
            return chats


def split_text(text: str) -> list[str]:
    """Pieces short enough for Telegram, broken between words."""
    pieces = []
    while _telegram_length(text) > _TELEGRAM_LIMIT:
        # Telegram counts an emoji as two, so this can be a little short of full.
        cut = _TELEGRAM_LIMIT
        while _telegram_length(text[:cut]) > _TELEGRAM_LIMIT:
            cut -= 1
        space = max(text.rfind(" ", 0, cut), text.rfind("\n", 0, cut))
        cut = space if space > 0 else cut
        pieces.append(text[:cut].rstrip())
        text = text[cut:].lstrip()
    return [*pieces, text]


def _telegram_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _chat_name(chat: dict) -> str:
    if chat.get("title"):
        return f"{chat['title']} (group)" if "group" in chat["type"] else chat["title"]
    name = " ".join(filter(None, (chat.get("first_name"), chat.get("last_name"))))
    return f"{name} (@{chat['username']})" if chat.get("username") else name


def _telegram(token: str, method: str, values: dict):
    # The token is part of the address, so no error text may include it.
    if not token.isascii() or any(c.isspace() or c in "/?#" for c in token):
        raise SendError("That isn't a bot token. Copy the whole token from BotFather.")
    request = urllib.request.Request(
        f"{_TELEGRAM_API}/bot{token}/{method}",
        data=json.dumps(values).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT) as response:
            return json.load(response)["result"]
    except urllib.error.HTTPError as exc:
        problem = _telegram_problem(exc)
    except (OSError, ValueError, KeyError):
        problem = "Could not reach Telegram. Check your internet connection."
    raise SendError(problem)


def _telegram_problem(exc: urllib.error.HTTPError) -> str:
    try:
        detail = json.load(exc).get("description", "")
    except (OSError, ValueError, AttributeError):
        detail = ""
    if exc.code in (401, 404):
        return "Telegram doesn't know that bot token. Copy the whole token from BotFather."
    if "upgraded" in detail:
        return ("That Telegram group has changed. Send a message in it, then find it again "
                "in Message Settings.")
    if exc.code == 403 or "chat not found" in detail:
        return ("The bot isn't allowed to message them. They need to open the bot and press "
                "Start, or add it to the group again.")
    if exc.code == 429:
        return "Telegram says too many messages were sent. Wait a minute and try again."
    return f"Telegram said: {detail or exc.code}"
