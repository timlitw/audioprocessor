"""The window's handling of finished recordings, with a stand-in Studio."""

import json
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog

import app.main_window as mw
from core.job import DONE, MISSED, RECORDING, SCHEDULED, Job, load_jobs, save_jobs

GOOD = """import json,sys,pathlib
p=pathlib.Path(sys.argv[2])
w=[{"word":x,"start":60.0+i,"end":61.0+i} for i,x in enumerate("now the announcements today".split())]
p.with_suffix(".json").write_text(json.dumps({"segments":[{"words":w}]}))
"""
BAD = """import sys,pathlib
pathlib.Path(sys.argv[2]).with_suffix(".error.txt").write_text("no model")
sys.exit(1)
"""


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def studio(tmp_path, monkeypatch):
    def use(code):
        script = tmp_path / "studio.py"
        script.write_text(code)
        monkeypatch.setattr(mw, "studio_command", lambda: [sys.executable, str(script)])
    return use


def ago(**kw):
    return (datetime.now(timezone.utc) - timedelta(**kw)).replace(tzinfo=None).isoformat(
        timespec="minutes")


def finished(qapp, tmp_path, **kw):
    """A window whose only job has just stopped recording."""
    window = mw.MainWindow()
    mp3 = tmp_path / "church_2026-12-20_1045.mp3"
    mp3.write_bytes(b"x")
    job = Job(church="c", service_time=ago(minutes=30), timezone="UTC", lead_minutes=0,
              status=RECORDING, output_path=str(mp3), **{"audio_start": 0.0, **kw})
    window.jobs = [job]
    window._on_done(job.id, "max duration reached", str(mp3))
    return window, job


def wait(qapp, window):
    deadline = time.time() + 20
    while window.transcriber is not None and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert window.transcriber is None


def test_weekly_job_reports_and_reschedules(qapp, tmp_path, studio):
    studio(GOOD)
    window, job = finished(qapp, tmp_path, repeat_weekly=True, listen_for="announcement")
    wait(qapp, window)
    assert job.status == SCHEDULED
    assert job.connect_at() > datetime.now(timezone.utc)
    assert job.first_match == 62.0
    assert job.found == '"announcement" at 00:01:02'
    assert load_jobs()[0].found == job.found


def test_end_is_reported(qapp, tmp_path, studio):
    studio(GOOD)
    window, job = finished(qapp, tmp_path, listen_for="announcement", end_at="today")
    wait(qapp, window)
    assert job.found == '"announcement" at 00:01:02 to 00:01:04'

    job.end_at = "never said"
    window._search(job, job.output_path)
    assert job.found.endswith("end not found")


def test_failed_transcription_says_why(qapp, tmp_path, studio):
    studio(BAD)
    window, job = finished(qapp, tmp_path, listen_for="announcement")
    wait(qapp, window)
    assert job.status == DONE
    assert job.found == "Transcription failed - no model"


def test_missing_studio_is_reported(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(mw, "studio_command", lambda: None)
    _, job = finished(qapp, tmp_path, listen_for="announcement")
    assert "not installed" in job.found


def test_blank_word_does_not_transcribe(qapp, tmp_path):
    window, job = finished(qapp, tmp_path)
    assert window.transcriber is None and job.found == ""


def test_silent_recording_is_not_transcribed(qapp, tmp_path):
    window, job = finished(qapp, tmp_path, listen_for="announcement", audio_start=None)
    assert window.transcriber is None and "no audio" in job.found


def test_changing_the_word_searches_without_recording_again(qapp, tmp_path, studio, monkeypatch):
    studio(GOOD)
    window, job = finished(qapp, tmp_path, listen_for="potluck")
    wait(qapp, window)
    assert job.found == '"potluck" was not heard'

    class Accepts:
        def __init__(self, job, *_): self.job = job
        def exec(self): return QDialog.DialogCode.Accepted
        def result_job(self):
            self.job.listen_for = "today"
            return self.job

    monkeypatch.setattr(mw, "JobDialog", Accepts)
    window.table.selectRow(0)
    window._on_edit()
    assert window.transcriber is None
    assert job.found == '"today" at 00:01:03'
    assert job.status == DONE       # its time is past, so it must not start again


def test_missed_week_is_rescheduled_when_the_app_opens(qapp):
    old = dict(service_time=ago(days=1), timezone="UTC")
    save_jobs([Job(repeat_weekly=True, **old), Job(**old)])
    weekly, once = mw.MainWindow().jobs
    assert weekly.status == SCHEDULED and "missed" in weekly.note
    assert once.status == MISSED


def test_awake_while_waiting(qapp, monkeypatch):
    window = mw.MainWindow()
    calls = []
    monkeypatch.setattr(window.keep_awake, "hold", lambda: calls.append("hold"))
    monkeypatch.setattr(window.keep_awake, "release", lambda: calls.append("release"))
    window._on_tick()
    window.jobs = [Job(service_time=ago(days=-2), timezone="UTC")]
    window._on_tick()
    assert calls == ["release", "hold"]


def test_dialog_round_trip(qapp):
    job = Job(service_time="2026-12-20T10:45", repeat_weekly=True, listen_for="a, b",
              end_at="c")
    result = mw.JobDialog(job).result_job()
    assert (result.repeat_weekly, result.listen_for, result.end_at) == (True, "a, b", "c")


# ------------------------------------------------------------------ messages


@pytest.fixture
def outbox(monkeypatch):
    """Stands in for the mail server. `outbox.fail` is a name it can't reach."""
    class Sent(list):
        fail = None
    sent = Sent()

    def send(entry):
        if entry["name"] == sent.fail:
            raise RuntimeError("No connection.")
        sent.append((entry["to"], entry["text"]))
    monkeypatch.setattr(mw.messages, "send", send)
    return sent


def settle(qapp, window):
    deadline = time.time() + 20
    while (window.transcriber or window.sender or window.tidying) and time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    assert window.transcriber is None and window.sender is None and not window.tidying


BOTH = dict(listen_for="announcement", email_to="a@x.org, b@x.org", telegram_to=["5"],
            message_due=True)


def test_found_section_goes_to_everyone_once(qapp, tmp_path, studio, outbox):
    studio(GOOD)
    window, job = finished(qapp, tmp_path, repeat_weekly=True, **BOTH)
    settle(qapp, window)
    assert [to for to, _ in outbox] == ["a@x.org", "b@x.org", "5"]
    assert all("now the announcements today" in text for _, text in outbox)
    assert job.sent.startswith("Sent") and not job.outbox and not job.message_due

    window._search(job, job.output_path)
    window._send_if_due(job)
    settle(qapp, window)
    assert len(outbox) == 3


@pytest.mark.parametrize("code, changes, expected", [
    (GOOD, dict(listen_for="potluck"), "not heard"),
    (GOOD, dict(audio_start=None), "silent"),
    (BAD, {}, "no model"),
])
def test_nothing_to_send_says_why(qapp, tmp_path, studio, outbox, code, changes, expected):
    studio(code)
    window, _ = finished(qapp, tmp_path, **{**BOTH, **changes})
    settle(qapp, window)
    assert len(outbox) == 3 and all(expected in text for _, text in outbox)


def test_stream_that_never_came_up_says_so(qapp, outbox):
    window = mw.MainWindow()
    job = Job(church="c", service_time=ago(minutes=30), timezone="UTC", status=RECORDING, **BOTH)
    window.jobs = [job]
    window._on_done(job.id, "error: stream is offline", "")
    settle(qapp, window)
    assert len(outbox) == 3 and "stream is offline" in outbox[0][1]


def test_claude_tidies_the_text_when_there_is_a_key(qapp, tmp_path, studio, outbox,
                                                   monkeypatch, own_secrets):
    own_secrets[mw.messages.CLAUDE_KEY] = "key"
    asked = []
    monkeypatch.setattr(mw.cleanup, "tidy", lambda heard, notes, key, *rest: (
        asked.append((heard, key)) or "Potluck today."
    ))
    studio(GOOD)
    window, job = finished(qapp, tmp_path, **BOTH)
    settle(qapp, window)
    assert len(asked) == 1 and asked[0][1] == "key"
    assert len(outbox) == 3
    text = outbox[0][1]
    assert text.index("Potluck today.") < text.index("Word for word")
    assert "now the announcements today" in text and "Tidied up by Claude" in text
    assert not job.message_due
    assert (job.heard, job.tidied) == ("now the announcements today", "Potluck today.")


def test_correcting_saves_it_and_can_send_it(qapp, tmp_path, studio, outbox,
                                            monkeypatch, own_secrets):
    own_secrets[mw.messages.CLAUDE_KEY] = "key"
    monkeypatch.setattr(mw.cleanup, "tidy", lambda *args: "Potluck tday.")
    studio(GOOD)
    window, job = finished(qapp, tmp_path, **BOTH)
    settle(qapp, window)
    outbox.clear()

    class Fixed:
        def __init__(self, heard, tidied, can_send, parent):
            assert (heard, tidied, can_send) == ("now the announcements today",
                                                 "Potluck tday.", True)
            self.corrected = "Potluck today."

        def exec(self):
            mw.cleanup.add_correction(job.heard, job.tidied, self.corrected)
            return mw.SAVE_AND_SEND
    monkeypatch.setattr(mw, "CorrectionDialog", Fixed)
    window.table.selectRow(0)
    window._on_correct()
    settle(qapp, window)
    assert len(outbox) == 3
    text = outbox[0][1]
    assert "Potluck today." in text and "corrected by hand" in text
    assert job.tidied == "Potluck today."
    assert mw.cleanup.recent_corrections()[-1]["corrected"] == "Potluck today."


def test_text_is_sent_as_heard_when_claude_fails(qapp, tmp_path, studio, outbox,
                                                 monkeypatch, own_secrets):
    own_secrets[mw.messages.CLAUDE_KEY] = "key"

    def tidy(heard, notes, key, *rest):
        raise mw.cleanup.CleanupError("Could not reach Claude.")
    monkeypatch.setattr(mw.cleanup, "tidy", tidy)
    studio(GOOD)
    window, _ = finished(qapp, tmp_path, **BOTH)
    settle(qapp, window)
    assert len(outbox) == 3
    text = outbox[0][1]
    assert "now the announcements today" in text
    assert "Not tidied up: Could not reach Claude." in text and "Word for word" not in text


def test_no_recipients_sends_nothing(qapp, tmp_path, studio, outbox):
    studio(GOOD)
    window, job = finished(qapp, tmp_path, listen_for="announcement")
    settle(qapp, window)
    assert not outbox and not job.sent


def test_retry_reaches_only_the_one_that_failed(qapp, tmp_path, studio, outbox):
    studio(GOOD)
    outbox.fail = "b@x.org"
    window, job = finished(qapp, tmp_path, **BOTH)
    settle(qapp, window)
    assert [to for to, _ in outbox] == ["a@x.org", "5"]
    assert "NOT SENT to b@x.org - No connection." in window._sent_text(job)
    assert load_jobs()[0].outbox[0]["to"] == "b@x.org"

    outbox.fail = None
    window.table.selectRow(0)
    assert window.send_button.isEnabled()
    window._on_send()
    settle(qapp, window)
    assert [to for to, _ in outbox] == ["a@x.org", "5", "b@x.org"]
    assert not job.outbox


def test_unsent_messages_survive_closing_and_wait_to_be_asked(qapp, outbox):
    entry = {"kind": "email", "to": "a@x.org", "name": "a@x.org", "subject": "s",
             "text": "t", "id": "1", "error": ""}
    save_jobs([Job(service_time=ago(days=1), timezone="UTC", status=DONE, outbox=[entry])])
    window = mw.MainWindow()
    window._on_tick()
    settle(qapp, window)
    assert not outbox and "may have arrived" in window._sent_text(window.jobs[0])


def test_later_parts_wait_for_a_failed_one(qapp, monkeypatch):
    tried = []

    def send(entry):
        tried.append(entry["text"])
        raise RuntimeError("No connection.")
    monkeypatch.setattr(mw.messages, "send", send)
    window = mw.MainWindow()
    job = Job(service_time=ago(days=1), timezone="UTC", status=DONE, telegram_to=["5"])
    window.jobs = [job]
    window._deliver(job, mw.messages.outgoing(job, "", "word " * 1500, mw.messages.Settings()))
    settle(qapp, window)
    assert len(tried) == 1 and [e["error"] for e in job.outbox] == ["No connection."] * 2


def test_closing_finishes_the_message_on_its_way(qapp, monkeypatch):
    sent = []

    def send(entry):
        time.sleep(0.3)
        sent.append(entry["to"])
    monkeypatch.setattr(mw.messages, "send", send)
    window = mw.MainWindow()
    job = Job(service_time=ago(days=1), timezone="UTC", status=DONE, email_to="a@x.org, b@x.org")
    window.jobs = [job]
    window._deliver(job, mw.messages.outgoing(job, "s", "t", mw.messages.Settings()))
    window.close()
    assert sent == ["a@x.org"]
    assert [e["to"] for e in load_jobs()[0].outbox] == ["b@x.org"]


def test_dialog_recipients(qapp):
    mw.messages.save_settings(mw.messages.Settings(chats={"5": "Ann", "6": "Bob"}))
    job = Job(service_time="2026-12-20T10:45", email_to="a@x.org", telegram_to=["6", "7"])
    dialog = mw.JobDialog(job)
    assert "Listen for" in dialog._sending_problem()
    dialog.listen_edit.setText("announcement")
    assert "Set up email" in dialog._sending_problem()
    result = dialog.result_job()
    assert (result.email_to, result.telegram_to) == ("a@x.org", ["6", "7"])
    dialog.email_edit.setText("ann at home")
    assert "isn't an email" in dialog._sending_problem()


def test_settings_dialog_saves_and_drops_another_bots_chats(qapp, own_secrets):
    from app.message_dialog import MessageDialog
    own_secrets["telegram bot token"] = "1:old"
    mw.messages.save_settings(mw.messages.Settings(chats={"5": "Ann"}, bot_name="old_bot"))
    dialog = MessageDialog()
    assert dialog.chat_list.count() == 1
    dialog.server_edit.setText("smtp.x.org")
    dialog.address_edit.setText("me@x.org")
    dialog.password_edit.setText("pw")
    dialog.token_edit.setText("2:new")
    dialog._on_save()
    saved = mw.messages.load_settings()
    assert (saved.smtp_server, saved.email_address, saved.chats) == ("smtp.x.org", "me@x.org", {})
    assert own_secrets == {"email password": "pw", "telegram bot token": "2:new"}


def test_rows_are_only_as_tall_as_their_text(qapp):
    save_jobs([
        Job(church="Pleasant Valley Church - Announcements", url="http://stream.example.com/1.mp3",
            service_time="2099-01-04T10:45", timezone="America/Denver"),
        Job(church="b", url="http://stream.example.com/1.mp3", service_time="2099-01-04T10:45",
            timezone="America/Denver", status=MISSED, note="a long reason " * 20),
    ])
    window = mw.MainWindow()
    window.resize(1800, 620)
    window.show()
    QTest.qWait(50)
    normal = window.table.verticalHeader().defaultSectionSize()
    assert window.table.rowHeight(0) == normal
    wrapped = window.table.rowHeight(1)
    assert wrapped > normal

    window.resize(3000, 620)
    QTest.qWait(50)
    assert window.table.rowHeight(1) < wrapped
    window.hide()


def test_setup_steps_show_as_formatted_text(qapp):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QLabel
    from app.message_dialog import MessageDialog
    dialog = MessageDialog()
    steps = [label for label in dialog.findChildren(QLabel) if "<ol>" in label.text()]
    assert len(steps) == 3
    assert all(label.textFormat() == Qt.TextFormat.RichText for label in steps)


def test_correction_window_saves_only_a_real_change(qapp):
    from app.correction_dialog import SAVE, CorrectionDialog
    dialog = CorrectionDialog("oh potluck", "Potluck.", can_send=False)
    assert dialog.send_button is None and not dialog.save_button.isEnabled()
    dialog.edit.setPlainText("Potluck today. ")
    assert dialog.save_button.isEnabled()
    dialog.save_button.click()
    assert dialog.result() == SAVE
    saved = mw.cleanup.load_corrections()
    assert [(c["heard"], c["claude"], c["corrected"]) for c in saved] == [
        ("oh potluck", "Potluck.", "Potluck today.")
    ]


def test_instructions_can_be_changed_and_reset(qapp):
    from app.claude_dialog import ClaudeDialog
    from core.messages import Settings
    for n in range(7):
        mw.cleanup.add_correction(f"heard {n}", "c", f"fixed {n}")
    settings = Settings()
    dialog = ClaudeDialog(settings)
    assert dialog.prompt_edit.toPlainText() == mw.cleanup.DEFAULT_INSTRUCTIONS
    assert "no longer shown" in dialog.fix_list.item(1).text()
    assert "no longer shown" not in dialog.fix_list.item(2).text()

    dialog.fix_list.setCurrentRow(6)
    dialog._on_delete()
    dialog.prompt_edit.setPlainText("Only say what was announced.")
    dialog._on_ok()
    assert settings.tidy_prompt == "Only say what was announced."
    assert [c["corrected"] for c in mw.cleanup.recent_corrections()] == [
        f"fixed {n}" for n in range(1, 6)
    ]

    dialog = ClaudeDialog(settings)
    assert dialog.prompt_edit.toPlainText() == "Only say what was announced."
    dialog.prompt_edit.setPlainText(mw.cleanup.DEFAULT_INSTRUCTIONS)
    dialog._on_ok()
    assert settings.tidy_prompt == ""
