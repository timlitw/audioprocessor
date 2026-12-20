"""Set up the email account and Telegram bot that messages are sent from."""

import math

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextDocument
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QVBoxLayout,
)

from app.claude_dialog import ClaudeDialog
from app.help_text import CLAUDE_STEPS, EMAIL_STEPS, TELEGRAM_STEPS
from app.task import Task
from core import cleanup, messages
from core.messages import SendError

_TEST_TEXT = "This is a test from Stream Recorder. It works."
_TEST_HEARD = (
    "Okay, what are the announcements today? I haven't even thought. Oh, it's potluck "
    "today. Yes. So no church this evening, potluck, everyone welcome."
)


class MessageDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Message Settings")
        self.setMinimumWidth(820)
        self.settings = messages.load_settings()
        self.task: Task | None = None

        self._build_ui()
        self._load()

    def _build_ui(self) -> None:
        root = QVBoxLayout()
        intro = QLabel("Fill in email, Telegram, or both. Then choose who gets each "
                       "recording's message in Edit, on the After Recording tab.")
        intro.setWordWrap(True)
        root.addWidget(intro)

        # --- email --------------------------------------------------------
        email_box = QGroupBox("Email")
        email_row = QHBoxLayout()
        email_row.addWidget(_steps(EMAIL_STEPS), 1)
        form = QFormLayout()
        self.server_edit = QLineEdit()
        self.server_edit.setPlaceholderText("e.g. smtp.gmail.com")
        form.addRow("SMTP server:", self.server_edit)
        self.address_edit = QLineEdit()
        self.address_edit.setPlaceholderText("the address to send from")
        form.addRow("Email address:", self.address_edit)
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Password:", self.password_edit)
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setToolTip("587 is usual. Some servers need 465.")
        form.addRow("Port:", self.port_spin)
        self.email_test = QPushButton("Send test to myself")
        self.email_test.clicked.connect(self._on_test_email)
        form.addRow("", self.email_test)
        email_row.addLayout(form, 1)
        email_box.setLayout(email_row)
        root.addWidget(email_box)

        # --- Telegram -----------------------------------------------------
        telegram_box = QGroupBox("Telegram")
        telegram_row = QHBoxLayout()
        telegram_row.addWidget(_steps(TELEGRAM_STEPS), 1)
        form = QFormLayout()
        self.token_edit = QLineEdit()
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Bot token:", self.token_edit)
        self.find_button = QPushButton("Find people and groups")
        self.find_button.clicked.connect(self._on_find)
        form.addRow("", self.find_button)
        self.bot_label = QLabel()
        self.bot_label.setOpenExternalLinks(True)
        form.addRow("Bot:", self.bot_label)
        self.chat_list = QListWidget()
        self.chat_list.setMaximumHeight(110)
        self.chat_list.currentItemChanged.connect(self._refresh)
        form.addRow("Can message:", self.chat_list)
        self.telegram_test = QPushButton("Send test to the selected one")
        self.telegram_test.clicked.connect(self._on_test_telegram)
        form.addRow("", self.telegram_test)
        telegram_row.addLayout(form, 1)
        telegram_box.setLayout(telegram_row)
        root.addWidget(telegram_box)

        # --- Claude -------------------------------------------------------
        claude_box = QGroupBox("Tidy up with Claude (optional)")
        claude_row = QHBoxLayout()
        claude_row.addWidget(_steps(CLAUDE_STEPS), 1)
        form = QFormLayout()
        self.claude_edit = QLineEdit()
        self.claude_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.claude_edit.setPlaceholderText("blank to send the computer's text as it is")
        form.addRow("API key:", self.claude_edit)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(80)
        self.notes_edit.setPlaceholderText(
            'e.g. "CE" is our Sunday evening service. The computer often writes it "C".'
        )
        form.addRow("Notes for Claude:", self.notes_edit)
        self.word_check = QCheckBox("Also send the word-for-word text")
        form.addRow("", self.word_check)
        self.claude_more = QPushButton("Instructions and corrections...")
        self.claude_more.clicked.connect(lambda: ClaudeDialog(self.settings, self).exec())
        form.addRow("", self.claude_more)
        self.claude_test = QPushButton("Try it")
        self.claude_test.clicked.connect(self._on_test_claude)
        form.addRow("", self.claude_test)
        claude_row.addLayout(form, 1)
        claude_box.setLayout(claude_row)
        root.addWidget(claude_box)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        # Error text can come from a mail server, so it's never read as HTML.
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        root.addWidget(self.status_label)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.accepted.connect(self._on_save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)
        self.setLayout(root)

    def _load(self) -> None:
        self.server_edit.setText(self.settings.smtp_server)
        self.address_edit.setText(self.settings.email_address)
        self.port_spin.setValue(self.settings.smtp_port)
        self.notes_edit.setPlainText(self.settings.tidy_notes)
        self.word_check.setChecked(self.settings.word_for_word)
        try:
            self.password_edit.setText(messages.load_secret(messages.EMAIL_PASSWORD))
            self.token_edit.setText(messages.load_secret(messages.BOT_TOKEN))
            self.claude_edit.setText(messages.load_secret(messages.CLAUDE_KEY))
        except SendError as exc:
            self.status_label.setText(str(exc))
        self.saved_bot = self._bot_id()
        self._show_chats()

    # --------------------------------------------------------------- actions

    def _on_test_email(self) -> None:
        settings = self._read_email()
        password = self.password_edit.text()
        if not messages.valid_address(settings.email_address):
            self.status_label.setText("Fill in the email address to send from.")
            return
        self._run(
            lambda: messages.send_email(
                settings, password, settings.email_address,
                "Stream Recorder test", _TEST_TEXT,
            ),
            "Sending a test email...",
            lambda _: self.status_label.setText(
                f"Sent. Look in the inbox of {settings.email_address}, and in its "
                "spam folder."
            ),
        )

    def _on_find(self) -> None:
        token = self.token_edit.text().strip()
        if not token:
            self.status_label.setText("Paste the bot token first.")
            return
        self._run(
            lambda: (messages.bot_name(token), messages.find_chats(token)),
            "Asking Telegram...", self._on_found,
        )

    def _on_found(self, result) -> None:
        name, chats = result
        if self._bot_id() != self.saved_bot:
            self.settings.chats = {}        # these belonged to a different bot
            self.saved_bot = self._bot_id()
        self.settings.bot_name = name
        self.settings.chats.update(chats)
        self._show_chats()
        self.status_label.setText(
            "Found. If someone is missing, have them open the bot and press Start, "
            "then click Find again."
            if self.settings.chats else
            "The token works, but nobody has contacted the bot in the last day. Open the "
            "bot with the link above, press Start, then click Find again."
        )

    def _on_test_telegram(self) -> None:
        item = self.chat_list.currentItem()
        token = self.token_edit.text().strip()
        chat_id, name = item.data(Qt.ItemDataRole.UserRole), item.text()
        self._run(
            lambda: messages.send_telegram(token, chat_id, _TEST_TEXT),
            "Sending a test message...",
            lambda _: self.status_label.setText(f"Sent to {name}."),
        )

    def _on_test_claude(self) -> None:
        key = self.claude_edit.text().strip()
        if not key:
            self.status_label.setText("Paste the API key first.")
            return
        notes = self.notes_edit.toPlainText()
        prompt = self.settings.tidy_prompt
        corrections = cleanup.recent_corrections()
        self._run(
            lambda: cleanup.tidy(_TEST_HEARD, notes, key, prompt, corrections),
            "Asking Claude...",
            lambda text: self.status_label.setText(
                f"It works. From a made-up example, Claude wrote:\n\n{text}"
            ),
        )

    def _on_save(self) -> None:
        settings = self._read_email()
        if (settings.smtp_server or settings.email_address) and not (
            settings.smtp_server and messages.valid_address(settings.email_address)
        ):
            QMessageBox.warning(
                self, "Stream Recorder",
                "Email needs both the SMTP server and a full email address. "
                "Clear both if you don't want email.",
            )
            return
        if self._bot_id() != self.saved_bot:
            settings.chats = {}
            settings.bot_name = ""
        try:
            messages.save_secret(messages.EMAIL_PASSWORD, self.password_edit.text())
            messages.save_secret(messages.BOT_TOKEN, self.token_edit.text().strip())
            messages.save_secret(messages.CLAUDE_KEY, self.claude_edit.text().strip())
            messages.save_settings(settings)
        except (SendError, OSError) as exc:
            QMessageBox.critical(self, "Stream Recorder", f"Could not save.\n\n{exc}")
            return
        self.accept()

    # --------------------------------------------------------------- helpers

    def _read_email(self) -> messages.Settings:
        self.settings.smtp_server = self.server_edit.text().strip()
        self.settings.email_address = self.address_edit.text().strip()
        self.settings.smtp_port = self.port_spin.value()
        self.settings.tidy_notes = self.notes_edit.toPlainText().strip()
        self.settings.word_for_word = self.word_check.isChecked()
        return self.settings

    def _bot_id(self) -> str:
        return self.token_edit.text().strip().partition(":")[0]

    def _show_chats(self) -> None:
        self.chat_list.clear()
        for chat_id, name in self.settings.chats.items():
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, chat_id)
            self.chat_list.addItem(item)
        name = self.settings.bot_name
        self.bot_label.setText(
            f'<a href="https://t.me/{name}">t.me/{name}</a>' if name else "not connected yet"
        )
        self._refresh()

    def _refresh(self) -> None:
        idle = self.task is None
        self.email_test.setEnabled(idle)
        self.find_button.setEnabled(idle)
        self.telegram_test.setEnabled(idle and self.chat_list.currentItem() is not None)
        self.claude_test.setEnabled(idle)
        self.claude_more.setEnabled(idle)
        # The window must outlive the call it's waiting for.
        self.buttons.setEnabled(idle)

    def _run(self, work, busy: str, on_success) -> None:
        self.status_label.setText(busy)
        self.task = Task(work, self)
        self.task.succeeded.connect(on_success)
        self.task.failed.connect(self.status_label.setText)
        self.task.finished.connect(self._on_idle)
        self._refresh()
        self.task.start()

    def _on_idle(self) -> None:
        self.task.deleteLater()
        self.task = None
        self._refresh()

    def reject(self) -> None:
        if self.task is None:
            super().reject()


class _Steps(QLabel):
    """Wrapped text that the window grows to fit.

    Qt doesn't pass a wrapped label's height up through a row of widgets, so
    the end of the text was cut off.
    """

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        # Measured apart from the label: Qt's own estimate comes up short for
        # HTML, and counts the minimum height set here.
        text = QTextDocument()
        text.setDefaultFont(self.font())
        text.setHtml(self.text())
        text.setTextWidth(self.width())
        height = math.ceil(text.size().height())
        if height != self.minimumHeight():
            self.setMinimumHeight(height)


def _steps(html: str) -> QLabel:
    label = _Steps(html)
    # Qt only guesses HTML when the text starts with a tag.
    label.setTextFormat(Qt.TextFormat.RichText)
    label.setWordWrap(True)
    label.setOpenExternalLinks(True)
    label.setAlignment(Qt.AlignmentFlag.AlignTop)
    return label
