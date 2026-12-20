"""Email and Telegram, against pretend servers on this machine."""

import email
import email.policy
import http.server
import json
import smtplib
import socketserver
import threading

import pytest

from core import messages
from core.job import Job
from core.messages import SendError, Settings
from core.transcript import Section


@pytest.fixture
def mail():
    """A mail server without encryption. `mail.refuse` is an address it rejects."""
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            say = lambda line: self.wfile.write(line.encode() + b"\r\n")
            say("220 hi")
            while line := self.rfile.readline().decode().strip():
                server.seen.append(line)
                if line.upper().startswith("EHLO"):
                    say("250 ok")
                elif line.upper().startswith("RCPT") and server.refuse in line:
                    say("550 no such person")
                elif line.upper() == "DATA":
                    say("354 go")
                    body = b""
                    while (part := self.rfile.readline()) != b".\r\n":
                        body += part
                    server.got.append(email.message_from_bytes(body, policy=email.policy.default))
                    say("250 ok")
                else:
                    say("250 ok")

    class Server(socketserver.ThreadingTCPServer):
        daemon_threads = True

    server = Server(("127.0.0.1", 0), Handler)
    server.got, server.seen, server.refuse = [], [], "nobody@"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


@pytest.fixture
def telegram(monkeypatch):
    """`telegram.replies` maps a method to (status, body)."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            method = self.path.rsplit("/", 1)[1]
            values = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.got.append((method, values))
            status, body = server.replies.get(method, (200, {"ok": True, "result": {}}))
            self.send_response(status)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.got, server.replies = [], {}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(
        messages, "_TELEGRAM_API", f"http://127.0.0.1:{server.server_port}")
    yield server
    server.shutdown()


def account(mail):
    return Settings(smtp_server="127.0.0.1", smtp_port=mail.server_address[1],
                    email_address="me@example.com")


def test_email_arrives(mail):
    messages.send_email(account(mail), "", "you@example.com", "Subject\nhere", "Café\nline 2")
    [got] = mail.got
    assert got["To"] == "you@example.com" and got["From"] == "me@example.com"
    assert got["Subject"] == "Subject here"
    assert got.get_content().split() == ["Café", "line", "2"]


def test_password_is_never_sent_without_encryption(mail):
    with pytest.raises(SendError, match="not sent"):
        messages.send_email(account(mail), "hunter2", "you@example.com", "s", "t")
    assert not mail.got and not any("AUTH" in line for line in mail.seen)


def test_email_problems_say_what_to_do(mail):
    with pytest.raises(SendError, match="spelling"):
        messages.send_email(account(mail), "", "nobody@example.com", "s", "t")
    with pytest.raises(SendError, match="isn't set up"):
        messages.send_email(Settings(), "", "you@example.com", "s", "t")
    with pytest.raises(SendError, match="Could not reach"):
        messages.send_email(
            Settings("127.0.0.1", 9, "me@example.com"), "", "you@example.com", "s", "t")

    refused = smtplib.SMTPAuthenticationError(535, b"no")
    assert "app password" in messages._email_problem(refused, Settings("smtp.gmail.com"))
    assert "Use a Gmail" in messages._email_problem(refused, Settings("smtp-mail.outlook.com"))


def test_telegram_message(telegram):
    messages.send_telegram("1:abc", "-100123", "hello")
    assert telegram.got == [("sendMessage", {"chat_id": -100123, "text": "hello"})]


@pytest.mark.parametrize("status, detail, expected", [
    (401, "Unauthorized", "bot token"),
    (403, "Forbidden: bot was blocked by the user", "press Start"),
    (400, "Bad Request: chat not found", "press Start"),
    (400, "Bad Request: group chat was upgraded to a supergroup chat", "group has changed"),
    (400, "Bad Request: something new", "something new"),
])
def test_telegram_problems_say_what_to_do(telegram, status, detail, expected):
    telegram.replies["sendMessage"] = (status, {"ok": False, "description": detail})
    with pytest.raises(SendError, match=expected):
        messages.send_telegram("1:abc", "5", "hello")


def test_token_is_not_in_errors():
    for token in ("1:secret", "1:sec ret"):
        with pytest.raises(SendError) as problem:
            messages.send_telegram(token, "5", "hello")
        assert "sec" not in str(problem.value)


def test_people_and_groups_are_found(telegram):
    def joined(status):
        return {"chat": {"id": -9, "type": "group", "title": "Left"},
                "new_chat_member": {"status": status}}
    updates = [
        {"message": {"chat": {"id": 5, "type": "private", "first_name": "Ann",
                              "last_name": "B", "username": "annb"}}},
        {"my_chat_member": {"chat": {"id": -7, "type": "supergroup", "title": "Youth"},
                            "new_chat_member": {"status": "member"}}},
        {"my_chat_member": joined("member")},
        {"my_chat_member": joined("left")},
        {"poll": {}},
    ]
    telegram.replies["getUpdates"] = (
        200, {"ok": True, "result": [{"update_id": i, **u} for i, u in enumerate(updates)]})
    assert messages.find_chats("1:abc") == {"5": "Ann B (@annb)", "-7": "Youth (group)"}


def test_long_text_is_split_between_words():
    text = "word " * 2000 + "\N{GRINNING FACE}" * 3000
    pieces = messages.split_text(text)
    assert all(0 < messages._telegram_length(piece) <= 4096 for piece in pieces)
    assert "".join(pieces).replace(" ", "") == text.replace(" ", "")
    assert messages.split_text("short") == ["short"]


def test_what_the_message_says():
    job = Job(church="Oak", recorded_at="2026-12-20T10:42", output_path="C:/r/oak.mp3")
    subject, text = messages.compose(job, Section(490, 522, "For announcements.", True))
    assert subject == "Oak - Sunday, December 20, 2026"
    assert "For announcements." in text and "00:08:10 to 00:08:42 in oak.mp3" in text
    assert "No ending" not in text

    assert "No ending" in messages.compose(job, Section(1, 2, "x", False))[1]
    subject, text = messages.compose(job, None, "It was silent.")
    assert subject.endswith("nothing to send") and "It was silent." in text


def test_tidied_message_puts_claudes_version_first():
    job = Job(church="Oak", recorded_at="2026-12-20T10:42", output_path="C:/r/oak.mp3")
    heard = Section(490, 522, "Oh, it's potluck today.", True)
    _, text = messages.compose(job, heard, tidied="Today is potluck.")
    assert text.index("Today is potluck.") < text.index("Word for word")
    assert "Oh, it's potluck today." in text and "Tidied up by Claude" in text

    _, text = messages.compose(job, heard, tidied="Today is potluck.", word_for_word=False)
    assert "Today is potluck." in text and "Oh, it's" not in text

    _, text = messages.compose(job, heard, tidy_problem="No internet.")
    assert "Oh, it's potluck today." in text and "Not tidied up: No internet." in text
    assert "Word for word" not in text


def test_corrected_message_says_so():
    job = Job(church="Oak", recorded_at="2026-12-20T10:42", output_path="C:/r/oak.mp3")
    heard = Section(490, 522, "Oh, it's potluck today.", True)
    subject, text = messages.compose(job, heard, tidied="Today is potluck.", corrected=True)
    assert subject.startswith("Corrected: Oak")
    assert "corrected by hand" in text and "Tidied up by Claude" not in text


def test_word_for_word_setting_survives_a_save():
    settings = Settings(tidy_notes="CE is the evening service.", word_for_word=False,
                        tidy_prompt="Be brief.")
    messages.save_settings(settings)
    assert messages.load_settings() == settings
    assert Settings().word_for_word


def test_fixing_an_address_redirects_only_what_was_stuck():
    stuck = {"kind": "email", "to": "typo@x.org", "subject": "s", "text": "t", "id": "1",
             "name": "typo@x.org", "error": "refused"}
    job = Job(email_to="ann@x.org, right@x.org", outbox=[stuck])
    messages.readdress(job, "ann@x.org, typo@x.org")
    assert [(e["to"], e["text"]) for e in job.outbox] == [("right@x.org", "t")]


def test_addresses():
    assert messages.addresses("a@x.org; b@x.org, ,a@x.org") == ["a@x.org", "b@x.org"]
    assert messages.valid_address("a.b@x.org")
    for bad in ("a", "a@x", "@x.org", "a b@x.org", "a@b@x.org", "Ann <a@x.org>", "a@x.org\nBcc"):
        assert not messages.valid_address(bad), bad


def test_settings_file_has_no_secrets(own_secrets):
    messages.save_secret(messages.EMAIL_PASSWORD, "hunter2")
    messages.save_settings(Settings("s", 465, "a@x.org", "bot", {"5": "Ann"}))
    assert messages.load_settings() == Settings("s", 465, "a@x.org", "bot", {"5": "Ann"})
    with open(messages.settings_path(), encoding="utf-8") as fh:
        assert "hunter2" not in fh.read()
    messages.save_secret(messages.EMAIL_PASSWORD, "")
    assert messages.load_secret(messages.EMAIL_PASSWORD) == "" and not own_secrets
