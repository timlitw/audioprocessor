"""Stream Recorder - schedule church streams, record them, stop when they go quiet."""

import os
import sys
from datetime import datetime, timezone

from PyQt6.QtCore import QEventLoop, QProcess, Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.correction_dialog import SAVE_AND_SEND, CorrectionDialog
from app.help_text import HelpDialog
from app.job_dialog import JobDialog, default_folder, format_duration, pretty
from app.message_dialog import MessageDialog
from app.task import Task
from core import cleanup, messages, startup
from core.job import (
    DONE, FAILED, MISSED, PENDING, RECORDING, SCHEDULED, Job, load_jobs, save_jobs,
)
from core.power import KeepAwake
from core.recorder import Recorder, RecordingJob, clock
from core.transcript import (
    Section, error_path, find_section, find_words, studio_command, transcript_path,
)

COLUMNS = ["Church", "Stream", "Starts", "Max", "Status"]

STATUS_COLORS = {
    RECORDING: QColor("#2e7d32"),
    FAILED: QColor("#c62828"),
    MISSED: QColor("#ef6c00"),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stream Recorder")
        self.resize(940, 620)

        self.keep_awake = KeepAwake()
        self.jobs: list[Job] = []
        self.active: dict[str, Recorder] = {}
        self.live: dict[str, str] = {}      # job id -> live status text

        # Transcription uses the whole CPU, so recordings wait their turn.
        self.transcribe_queue: list[tuple[str, str]] = []   # job id, recording
        self.transcriber: QProcess | None = None

        # One at a time, so a long message's parts arrive in order.
        self.send_queue: list[tuple[str, dict]] = []        # job id, message
        self.sender: Task | None = None
        self.tidying: dict[str, Task] = {}                  # job id -> asking Claude

        self._build_ui()
        self._restore_queue()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._on_tick)
        self.timer.start(1000)

    # --------------------------------------------------------------- layout

    def _build_ui(self) -> None:
        root = QVBoxLayout()

        heading = QLabel("Scheduled Recordings")
        heading.setStyleSheet("font-size: 15px; font-weight: bold;")
        heading_row = QHBoxLayout()
        heading_row.addWidget(heading)
        heading_row.addStretch()
        settings_button = QPushButton("Message Settings")
        settings_button.clicked.connect(lambda: MessageDialog(self).exec())
        help_button = QPushButton("Help")
        help_button.clicked.connect(lambda: HelpDialog(self).exec())
        heading_row.addWidget(settings_button)
        heading_row.addWidget(help_button)
        root.addLayout(heading_row)

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        rows = self.table.verticalHeader()
        rows.setMinimumSectionSize(rows.defaultSectionSize())
        self.table.doubleClicked.connect(self._on_edit)
        self.table.itemSelectionChanged.connect(self._refresh_buttons)

        header = self.table.horizontalHeader()
        for index in range(len(COLUMNS)):
            mode = (
                QHeaderView.ResizeMode.Stretch
                if COLUMNS[index] == "Status"
                else QHeaderView.ResizeMode.ResizeToContents
            )
            header.setSectionResizeMode(index, mode)
        # A wider column needs fewer lines, so the rows have to follow. They
        # can only be measured once the table has finished laying itself out.
        self.row_timer = QTimer(self)
        self.row_timer.setSingleShot(True)
        self.row_timer.timeout.connect(self.table.resizeRowsToContents)
        header.sectionResized.connect(lambda *_: self.row_timer.start(0))
        root.addWidget(self.table, 1)

        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.clicked.connect(self._on_add)
        self.edit_button = QPushButton("Edit")
        self.edit_button.clicked.connect(self._on_edit)
        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self._on_remove)
        self.start_button = QPushButton("Start Now")
        self.start_button.clicked.connect(self._on_start_now)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self._on_stop)

        for button in (self.add_button, self.edit_button, self.remove_button):
            button.setMinimumHeight(32)
            button_row.addWidget(button)
        button_row.addStretch()
        self.transcript_button = QPushButton("Transcript")
        self.transcript_button.setToolTip(
            "Open the last recording's transcript in Transcription Studio,\n"
            "or make one if it hasn't been transcribed."
        )
        self.transcript_button.clicked.connect(self._on_transcript)

        self.send_button = QPushButton("Send")
        self.send_button.setToolTip(
            "Try again to send a message that failed, or send the last\n"
            "recording's text again. It asks first before sending again."
        )
        self.send_button.clicked.connect(self._on_send)

        self.correct_button = QPushButton("Correct...")
        self.correct_button.setToolTip(
            "Fix Claude's version of the last recording. Claude sees your\n"
            "corrections next time, and you can send the fixed version."
        )
        self.correct_button.clicked.connect(self._on_correct)

        for button in (self.transcript_button, self.correct_button, self.send_button,
                       self.start_button, self.stop_button):
            button.setMinimumHeight(32)
            button_row.addWidget(button)
        root.addLayout(button_row)

        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("color: #888;")
        root.addWidget(self.summary_label)

        if sys.platform == "win32":
            self.startup_check = QCheckBox("Open Stream Recorder when I sign in to Windows")
            self.startup_check.setChecked(startup.is_enabled())
            self.startup_check.toggled.connect(self._on_startup_toggled)
            root.addWidget(self.startup_check)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(5000)
        self.log_view.setMinimumHeight(150)
        root.addWidget(self.log_view)

        container = QWidget()
        container.setLayout(root)
        self.setCentralWidget(container)
        self._refresh_buttons()

    # ---------------------------------------------------------------- queue

    def _restore_queue(self) -> None:
        self.jobs = load_jobs()

        # Anything that should have run while the app was shut is reported,
        # not started late behind your back.
        now = datetime.now(timezone.utc)
        for job in self.jobs:
            for entry in job.outbox:
                entry["error"] = entry["error"] or (
                    "The app closed before it was finished, so it may have arrived."
                )
            if job.status == RECORDING:
                job.status = FAILED
                job.note = "interrupted - the app closed mid-recording"
            elif job.status == SCHEDULED:
                connect_at = job.connect_at()
                if connect_at is not None and connect_at < now:
                    job.status = MISSED
                    job.note = "missed while the app was closed"

            if job.repeat_weekly and job.status in (FAILED, MISSED):
                self._log(f"{job.display_name()}: {job.note}. Next week is scheduled.")
                job.reschedule_weekly(now)

        if self.jobs:
            self._log(f"Loaded {len(self.jobs)} saved recording(s).")
        self._rebuild_table()
        self._save()

    def _save(self) -> None:
        try:
            save_jobs(self.jobs)
        except OSError as exc:
            self._log(f"Could not save the queue: {exc}")

    def _selected(self) -> Job | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        index = rows[0].row()
        if 0 <= index < len(self.jobs):
            return self.jobs[index]
        return None

    # ----------------------------------------------------------------- table

    def _rebuild_table(self) -> None:
        selected = self._selected()
        self.table.setRowCount(len(self.jobs))

        for row, job in enumerate(self.jobs):
            connect_at = job.connect_at()
            starts = pretty(connect_at) if connect_at else "(bad time zone)"

            values = [
                job.display_name(),
                _host(job.url),
                starts,
                format_duration(job.max_seconds),
                "",
            ]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                if column == 1:
                    item.setToolTip(job.url)
                self.table.setItem(row, column, item)

        self._refresh_status_cells()

        if selected is not None:
            for row, job in enumerate(self.jobs):
                if job.id == selected.id:
                    self.table.selectRow(row)
                    break
        self._refresh_buttons()

    def _refresh_status_cells(self) -> None:
        """Called every second - this is the live per-stream status."""
        now = datetime.now(timezone.utc)

        for row, job in enumerate(self.jobs):
            item = self.table.item(row, len(COLUMNS) - 1)
            if item is None:
                continue
            text = self._status_text(job, now)
            if text != item.text():
                item.setText(text)
                self.table.resizeRowToContents(row)     # long reasons wrap
            color = STATUS_COLORS.get(job.status)
            if color is not None:
                item.setForeground(color)

        pending = sum(1 for job in self.jobs if job.status in PENDING)
        recording = len(self.active)
        if pending:
            self.summary_label.setText(
                f"{recording} recording, {pending - recording} waiting "
                f"- this machine will not sleep."
            )
        elif self.transcriber is not None:
            self.summary_label.setText("Transcribing - this machine will not sleep.")
        else:
            self.summary_label.setText("Nothing scheduled.")

    def _status_text(self, job: Job, now: datetime) -> str:
        if job.status == RECORDING:
            return self.live.get(job.id, "Recording...")

        if job.status == SCHEDULED:
            connect_at = job.connect_at()
            if connect_at is None:
                return "Bad time zone - edit this job"
            remaining = (connect_at - now).total_seconds()
            if remaining <= 0:
                return "Starting..."
            text = f"Waiting - starts in {_countdown(remaining)}"
            last = "  |  ".join(filter(None, (job.found or job.note, self._sent_text(job))))
            return f"{text}  |  Last time: {last}" if last else text

        return "  |  ".join(
            filter(None, (job.note or job.status, job.found, self._sent_text(job)))
        )

    def _sent_text(self, job: Job) -> str:
        if self._is_sending(job):
            return "Sending..."
        if job.outbox:
            entry = job.outbox[0]
            return f"NOT SENT to {entry['name']} - {entry['error']} Then click Send."
        return job.sent

    def _refresh_buttons(self) -> None:
        job = self._selected()
        running = job is not None and job.id in self.active

        self.edit_button.setEnabled(job is not None and not running)
        self.remove_button.setEnabled(job is not None)
        self.start_button.setEnabled(job is not None and not running)
        self.stop_button.setEnabled(running)
        self.transcript_button.setEnabled(
            job is not None and not running and os.path.exists(job.output_path)
        )
        self.correct_button.setEnabled(
            job is not None and not running and bool(job.tidied)
            and job.id not in self.tidying
        )
        self.send_button.setEnabled(
            job is not None and not running and not self._is_sending(job)
            and job.id not in self.tidying
            and bool(job.outbox or (
                (job.email_to or job.telegram_to)
                and os.path.exists(transcript_path(job.output_path))
            ))
        )

    # --------------------------------------------------------------- actions

    def _on_add(self) -> None:
        template = Job(folder=default_folder())
        if self.jobs:
            # Carry the last job's settings forward - the next church usually
            # wants the same shape of recording.
            last = self.jobs[-1]
            template.folder = last.folder
            template.timezone = last.timezone
            template.lead_minutes = last.lead_minutes
            template.max_seconds = last.max_seconds
            template.silence_minutes = last.silence_minutes
            template.threshold_db = last.threshold_db
            template.retry_minutes = last.retry_minutes

        dialog = JobDialog(template, self, "Add Recording")
        if dialog.exec():
            job = dialog.result_job()
            if job.repeat_weekly:
                job.reschedule_weekly(datetime.now(timezone.utc))
            self.jobs.append(job)
            self._log(f"Added {job.display_name()} - {pretty(job.connect_at())}")
            self._rebuild_table()
            self._save()

    def _on_edit(self) -> None:
        job = self._selected()
        if job is None or job.id in self.active:
            return

        searched_for = (job.listen_for, job.end_at)
        old_email_to = job.email_to
        dialog = JobDialog(job, self, f"Edit {job.display_name()}")
        if dialog.exec():
            edited = dialog.result_job()
            now = datetime.now(timezone.utc)
            if edited.repeat_weekly:
                edited.reschedule_weekly(now)
            elif edited.status in (MISSED, FAILED, DONE) and edited.connect_at() > now:
                # A time still in the past stays finished. Rescheduling it would
                # start recording immediately.
                edited.status = SCHEDULED
                edited.note = ""
                edited.found = ""
            if (edited.listen_for, edited.end_at) != searched_for and os.path.exists(
                transcript_path(edited.output_path)
            ):
                self._search(edited, edited.output_path)
            messages.readdress(edited, old_email_to)
            self._log(f"Updated {edited.display_name()}")
            self._rebuild_table()
            self._save()

    def _on_remove(self) -> None:
        job = self._selected()
        if job is None:
            return

        if job.id in self.active:
            answer = QMessageBox.question(
                self, "Stream Recorder",
                f"{job.display_name()} is recording right now.\n\n"
                "Stop it and remove it from the list?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self.active[job.id].request_stop("stopped - removed from the list")

        self.jobs = [existing for existing in self.jobs if existing.id != job.id]
        self._log(f"Removed {job.display_name()}")
        self._rebuild_table()
        self._save()

    def _on_start_now(self) -> None:
        job = self._selected()
        if job is None or job.id in self.active:
            return

        if job.status in (DONE, FAILED, MISSED):
            answer = QMessageBox.question(
                self, "Stream Recorder",
                f"Start recording {job.display_name()} now?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._begin(job)

    def _on_stop(self) -> None:
        job = self._selected()
        if job is None:
            return
        recorder = self.active.get(job.id)
        if recorder is not None:
            self._log(f"{job.display_name()}: stopping...")
            recorder.request_stop()

    # ------------------------------------------------------------- scheduler

    def _on_tick(self) -> None:
        now = datetime.now(timezone.utc)

        if self.transcriber is not None or self.sender is not None or any(
            j.status in PENDING for j in self.jobs
        ):
            self.keep_awake.hold()
        else:
            self.keep_awake.release()

        for job in self.jobs:
            if job.status != SCHEDULED or job.id in self.active:
                continue
            connect_at = job.connect_at()
            if connect_at is not None and now >= connect_at:
                self._begin(job)

        self._refresh_status_cells()

    def _begin(self, job: Job) -> None:
        job.status = RECORDING
        job.note = ""
        job.audio_start = None
        job.found = ""
        job.first_match = None
        job.recorded_at = datetime.now(job.zone()).replace(tzinfo=None).isoformat(
            timespec="minutes"
        )
        job.message_due = bool(job.email_to or job.telegram_to)
        job.sent = ""
        job.heard = job.tidied = ""
        job.output_path = self._output_path(job)
        self.live[job.id] = "Connecting..."

        recording = RecordingJob(
            url=job.url,
            output_path=job.output_path,
            max_seconds=job.max_seconds,
            silence_limit_seconds=job.silence_minutes * 60,
            silence_threshold_db=job.threshold_db,
            retry_seconds=job.retry_minutes * 60,
        )

        name = job.display_name()
        self._log(f"{name}: recording to {job.output_path}")

        recorder = Recorder(recording, self)
        job_id = job.id
        recorder.log.connect(lambda text, n=name: self._log(f"{n}: {text}"))
        recorder.status.connect(lambda text, i=job_id: self._on_status(i, text))
        recorder.audio_detected.connect(lambda at, i=job_id: self._on_audio(i, at))
        recorder.progress.connect(lambda at, i=job_id: self._on_progress(i, at))
        recorder.done.connect(
            lambda reason, path, i=job_id: self._on_done(i, reason, path)
        )

        self.active[job.id] = recorder
        recorder.start()

        self._rebuild_table()
        self._save()

    # -------------------------------------------------------- recorder events

    def _on_status(self, job_id: str, text: str) -> None:
        self.live[job_id] = text
        self._refresh_status_cells()

    def _on_audio(self, job_id: str, stream_seconds: float) -> None:
        job = self._job(job_id)
        if job is not None:
            job.audio_start = stream_seconds

    def _on_progress(self, job_id: str, stream_seconds: float) -> None:
        job = self._job(job_id)
        if job is None:
            return
        text = f"Recording {clock(stream_seconds)}"
        if job.audio_start is not None:
            text += f"  -  audio began at {clock(job.audio_start)}"
        else:
            text += "  -  waiting for audio"
        self.live[job_id] = text

    def _on_done(self, job_id: str, reason: str, path: str) -> None:
        self.active.pop(job_id, None)
        self.live.pop(job_id, None)

        job = self._job(job_id)
        if job is not None:
            name = job.display_name()
            if reason.startswith("error:"):
                detail = reason[6:].strip()
                job.status = FAILED
                job.note = f"Failed - {detail}"
                self._log(f"{name}: failed - {detail}")
                self._send_if_due(job, f"There was no recording. {detail}")
            else:
                size_mb = 0.0
                if path and os.path.exists(path):
                    size_mb = os.path.getsize(path) / (1024 * 1024)
                job.status = DONE
                if job.audio_start is not None:
                    job.note = (
                        f"Done - audio starts at {clock(job.audio_start)} "
                        f"- {size_mb:.1f} MB"
                    )
                    self._log(
                        f"{name}: finished - {reason}. {size_mb:.1f} MB. "
                        f"Trim point: audio starts {clock(job.audio_start)} into the file."
                    )
                else:
                    job.note = f"Done - no audio detected - {size_mb:.1f} MB"
                    self._log(
                        f"{name}: finished - {reason}. "
                        "No audio was ever detected on this stream."
                    )
                if job.listen_for and path and os.path.exists(path):
                    if job.audio_start is None:
                        # Whisper is slow on silence and can invent words in it.
                        job.found = "Not transcribed - no audio was heard"
                        self._send_if_due(
                            job, "The stream was silent the whole time, so there is no text."
                        )
                    else:
                        self._queue_transcription(job)

            if job.repeat_weekly:
                job.reschedule_weekly(datetime.now(timezone.utc))
                self._log(f"{name}: next recording {pretty(job.connect_at())}")

        self._rebuild_table()
        self._save()

    # --------------------------------------------------------- transcription

    def _on_transcript(self) -> None:
        job = self._selected()
        if job is None:
            return

        transcript = transcript_path(job.output_path)
        if not os.path.exists(transcript):
            self._queue_transcription(job)
            self._save()
            return

        studio = studio_command()
        if studio is None:
            QMessageBox.warning(
                self, "Stream Recorder", "Transcription Studio is not installed."
            )
            return
        QProcess.startDetached(
            studio[0], [*studio[1:], transcript, "--at", str(job.first_match or 0)]
        )

    def _queue_transcription(self, job: Job) -> None:
        entry = (job.id, job.output_path)
        if entry in self.transcribe_queue:
            return
        # Replaced when it finishes, so this is what's left if the app closes.
        job.found = "Transcription not finished - click Transcript"
        self.transcribe_queue.append(entry)
        self._next_transcription()

    def _next_transcription(self) -> None:
        """The entry being transcribed stays at the front until it finishes."""
        if self.transcriber is not None or not self.transcribe_queue:
            return
        recording = self.transcribe_queue[0][1]

        studio = studio_command()
        if studio is None:
            self._finish_transcription("Transcription Studio is not installed")
            return

        self._log(f"Transcribing {os.path.basename(recording)}...")
        process = QProcess(self)
        process.setStandardOutputFile(QProcess.nullDevice())
        process.setStandardErrorFile(QProcess.nullDevice())
        process.finished.connect(lambda code, _status: self._on_transcribed(code))
        process.errorOccurred.connect(self._on_transcribe_error)
        self.transcriber = process
        process.start(studio[0], [*studio[1:], "--transcribe", recording])

    def _on_transcribe_error(self, error: QProcess.ProcessError) -> None:
        # Every other error is followed by finished().
        if error == QProcess.ProcessError.FailedToStart:
            self._finish_transcription("Transcription Studio would not start")

    def _on_transcribed(self, code: int) -> None:
        recording = self.transcribe_queue[0][1]
        if code == 0 and os.path.exists(transcript_path(recording)):
            self._finish_transcription()
            return
        try:
            with open(error_path(recording), encoding="utf-8") as fh:
                problem = fh.read().strip()
        except OSError:
            problem = "Transcription Studio stopped unexpectedly"
        self._finish_transcription(problem)

    def _finish_transcription(self, problem: str = "") -> None:
        job_id, recording = self.transcribe_queue.pop(0)
        if self.transcriber is not None:
            self.transcriber.deleteLater()
            self.transcriber = None

        job = self._job(job_id)
        if job is not None and job.output_path == recording:
            if problem:
                job.found = f"Transcription failed - {problem}"
                self._log(f"{job.display_name()}: {job.found}")
                self._send_if_due(
                    job, f"The recording could not be turned into text. {problem}"
                )
            else:
                self._search(job, recording)
                self._send_if_due(job)

        self._refresh_status_cells()
        self._save()
        self._next_transcription()

    def _search(self, job: Job, recording: str) -> None:
        """Look for the job's words in a transcript that already exists."""
        job.first_match = None
        if not job.listen_for:
            job.found = "Transcribed"
            return

        try:
            matches = find_words(transcript_path(recording), job.listen_for)
            section = None
            if job.end_at:
                section = find_section(
                    transcript_path(recording), job.listen_for, job.end_at
                )
        except (OSError, ValueError) as exc:
            job.found = f"Could not read the transcript - {exc}"
            return

        if matches:
            job.first_match = matches[0][0]
            job.found = f'"{job.listen_for}" at {clock(job.first_match)}'
            if section is not None:
                job.found += (
                    f" to {clock(section.end)}" if section.end_found
                    else " - end not found"
                )
            elif len(matches) > 1:
                job.found += f" (+{len(matches) - 1} more)"
        else:
            job.found = f'"{job.listen_for}" was not heard'

        self._log(f"{job.display_name()}: {job.found}")
        if section is not None:
            if not section.end_found:
                self._log(f"    No ending was heard, so this stops at {clock(section.end)}.")
            self._log(f"    {section.text}")
            return
        for at, context in matches:
            self._log(f"    {clock(at)}  ...{context}...")

    # --------------------------------------------------------------- sending

    def _send_if_due(self, job: Job, problem: str = "") -> None:
        """Send a finished recording's message, once."""
        if job.message_due and job.id not in self.tidying:
            self._prepare(job, problem, lambda entries: self._send_prepared(job, entries))

    def _send_prepared(self, job: Job, entries: list[dict]) -> None:
        if job.message_due:
            job.message_due = False
            self._deliver(job, entries)

    def _find(self, job: Job, problem: str = "") -> tuple[Section | None, str]:
        """The part to send, or why there isn't one."""
        if problem:
            return None, problem
        try:
            section = find_section(transcript_path(job.output_path), job.listen_for, job.end_at)
        except (OSError, ValueError) as exc:
            return None, f"The transcript could not be read. {exc}"
        return section, f'"{job.listen_for}" was not heard in this recording.'

    def _prepare(self, job: Job, problem: str, then) -> None:
        """Find what to send, have Claude tidy it if set up, then call `then(entries)`."""
        section, problem = self._find(job, problem)
        settings = messages.load_settings()

        def finish(tidied: str = "", tidy_problem: str = "") -> None:
            self.tidying.pop(job.id, None)
            if self._job(job.id) is None:
                return
            job.heard = section.text if section else ""
            job.tidied = tidied
            self._save()
            subject, text = messages.compose(
                job, section, problem, tidied, tidy_problem, settings.word_for_word
            )
            then(messages.outgoing(job, subject, text, settings))

        try:
            key = messages.load_secret(messages.CLAUDE_KEY)
        except messages.SendError as exc:
            key = ""
            self._log(f"{job.display_name()}: {exc}")
        if section is None or not key:
            finish()
            return

        self._log(f"{job.display_name()}: asking Claude to tidy up the text")
        corrections = cleanup.recent_corrections()
        task = Task(lambda: cleanup.tidy(
            section.text, settings.tidy_notes, key, settings.tidy_prompt, corrections
        ), self)
        task.succeeded.connect(lambda tidied: finish(tidied))
        task.failed.connect(lambda error: (
            self._log(f"{job.display_name()}: not tidied up - {error}"),
            finish(tidy_problem=error),
        ))
        task.finished.connect(task.deleteLater)
        self.tidying[job.id] = task
        self._refresh_buttons()
        task.start()

    def _on_correct(self) -> None:
        job = self._selected()
        if job is None or not job.tidied:
            return
        dialog = CorrectionDialog(
            job.heard, job.tidied, bool(job.email_to or job.telegram_to), self
        )
        result = dialog.exec()
        if not result:
            return
        job.tidied = dialog.corrected
        self._save()
        self._log(f"{job.display_name()}: correction saved for Claude")
        if result == SAVE_AND_SEND:
            section, problem = self._find(job)
            if section is None:
                QMessageBox.warning(self, "Stream Recorder", problem)
                return
            settings = messages.load_settings()
            subject, text = messages.compose(
                job, section, tidied=dialog.corrected,
                word_for_word=settings.word_for_word, corrected=True,
            )
            self._deliver(job, messages.outgoing(job, subject, text, settings))
        self._refresh_buttons()

    def _on_send(self) -> None:
        job = self._selected()
        if job is None or job.id in self.tidying:
            return
        if job.outbox:
            self._deliver(job, [])
            return
        self._prepare(job, "", lambda entries: self._confirm_send(job, entries))

    def _confirm_send(self, job: Job, entries: list[dict]) -> None:
        self._refresh_buttons()
        if not entries:
            return
        names = "\n".join(dict.fromkeys(entry["name"] for entry in entries))
        box = QMessageBox(self)
        box.setWindowTitle("Stream Recorder")
        box.setIcon(QMessageBox.Icon.Question)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(
            f"Send this to:\n\n{names}\n\n"
            + ("They have already been sent a message for this recording.\n\n" if job.sent
               else "")
            + entries[0]["text"][:1500]
        )
        box.setStandardButtons(
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel
        )
        box.setDefaultButton(QMessageBox.StandardButton.Cancel)
        if box.exec() == QMessageBox.StandardButton.Yes:
            job.message_due = False
            self._deliver(job, entries)

    def _deliver(self, job: Job, new: list[dict]) -> None:
        """Send `new`, or everything still unsent if there is nothing new.

        An earlier failure is never retried on its own, because a message can
        arrive even though the connection broke before the server said so.
        """
        job.outbox += new
        for entry in new or job.outbox:
            entry["error"] = ""
            self.send_queue.append((job.id, entry))
        self._save()        # before sending, so closing the app can't lose them
        self._next_send()

    def _next_send(self) -> None:
        if self.sender is None and self.send_queue:
            entry = self.send_queue[0][1]
            self.sender = Task(lambda: messages.send(entry), self)
            self.sender.succeeded.connect(lambda _: self._on_sent(""))
            self.sender.failed.connect(self._on_sent)
            self.sender.finished.connect(self.sender.deleteLater)
            self.sender.start()
        self._refresh_status_cells()
        self._refresh_buttons()

    def _on_sent(self, error: str) -> None:
        job_id, entry = self.send_queue.pop(0)
        self.sender = None

        job = self._job(job_id)
        if job is None:
            # Removed from the list, so the rest of its messages go too.
            self.send_queue = [item for item in self.send_queue if item[0] != job_id]
        elif error:
            entry["error"] = error
            self._log(f"{job.display_name()}: not sent to {entry['name']} - {error}")
            # The rest of a long message makes no sense without this part.
            for item in list(self.send_queue):
                later = item[1]
                if item[0] == job_id and (later["kind"], later["to"]) == (
                    entry["kind"], entry["to"]
                ):
                    later["error"] = error
                    self.send_queue.remove(item)
        else:
            job.outbox = [e for e in job.outbox if e["id"] != entry["id"]]
            job.sent = f"Sent {datetime.now():%b %d, %H:%M}"
            self._log(f"{job.display_name()}: sent to {entry['name']}")

        self._save()
        self._next_send()

    def _is_sending(self, job: Job) -> bool:
        return any(job_id == job.id for job_id, _ in self.send_queue)

    # --------------------------------------------------------------- helpers

    def _on_startup_toggled(self, enabled: bool) -> None:
        try:
            startup.set_enabled(enabled)
        except OSError as exc:
            self._log(f"Could not change the sign-in setting: {exc}")

    def _job(self, job_id: str) -> Job | None:
        for job in self.jobs:
            if job.id == job_id:
                return job
        return None

    def _output_path(self, job: Job) -> str:
        folder = job.folder or default_folder()
        os.makedirs(folder, exist_ok=True)

        stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
        name = _safe_name(job.church) or "recording"
        path = os.path.join(folder, f"{name}_{stamp}.mp3")

        # Two churches can start at the same minute; never overwrite.
        counter = 2
        while os.path.exists(path):
            path = os.path.join(folder, f"{name}_{stamp}-{counter}.mp3")
            counter += 1
        return path

    def _log(self, message: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"{stamp}  {message}")

    def closeEvent(self, event) -> None:
        if self.active:
            answer = QMessageBox.question(
                self, "Stream Recorder",
                f"{len(self.active)} recording(s) still running.\n\n"
                "Stop them and close?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            for recorder in list(self.active.values()):
                recorder.request_stop("stopped - app closed")
            for recorder in list(self.active.values()):
                recorder.wait(5000)

        if self.transcriber is not None:
            answer = QMessageBox.question(
                self, "Stream Recorder",
                "A recording is still being transcribed.\n\n"
                "Stop and close? The recording is kept, and the Transcript "
                "button can start it again.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.transcriber.blockSignals(True)
            self.transcriber.kill()
            self.transcriber.waitForFinished(5000)

        for task in list(self.tidying.values()):
            # Its message stays due; the Send button can make it again.
            task.blockSignals(True)
            task.wait()

        if self.sender is not None:
            # The one on its way can't be called back. Let it finish, and keep the rest.
            self.send_queue = self.send_queue[:1]
            self.sender.wait()
            QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)

        self.keep_awake.release()
        self._save()
        event.accept()


# ---------------------------------------------------------------- formatting


def _countdown(seconds: float) -> str:
    total = int(seconds)
    days, remainder = divmod(total, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


def _safe_name(text: str) -> str:
    cleaned = "".join(c for c in text if c.isalnum() or c in " _-").strip()
    return "-".join(cleaned.split())


def _host(url: str) -> str:
    try:
        return url.split("//", 1)[1].split("/", 1)[0].split(":", 1)[0]
    except IndexError:
        return url
