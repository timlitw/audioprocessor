"""Fix Claude's version of the last recording, so it does better next time."""

from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import cleanup

SAVE = 1
SAVE_AND_SEND = 2


class CorrectionDialog(QDialog):
    """`exec()` returns SAVE, SAVE_AND_SEND, or 0 for cancel.

    `corrected` holds the fixed text afterwards. The correction is already
    saved by then; sending is left to the caller.
    """

    def __init__(self, heard: str, tidied: str, can_send: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Correct Claude's Version")
        self.setMinimumSize(700, 560)
        self.heard = heard
        self.tidied = tidied
        self.corrected = ""

        root = QVBoxLayout()
        root.addWidget(QLabel("What the computer heard:"))
        heard_view = QPlainTextEdit(heard)
        heard_view.setReadOnly(True)
        root.addWidget(heard_view, 1)

        root.addWidget(QLabel("What Claude wrote. Change it to what it should have said:"))
        self.edit = QPlainTextEdit(tidied)
        self.edit.textChanged.connect(self._refresh)
        root.addWidget(self.edit, 1)

        note = QLabel(
            f"Claude is shown your last {cleanup.EXAMPLES} corrections each time, as "
            "examples of how you want it written. They can be seen and deleted in "
            "Message Settings, under Instructions and corrections."
        )
        note.setWordWrap(True)
        root.addWidget(note)

        buttons = QDialogButtonBox()
        self.save_button = buttons.addButton(
            "Save correction", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.save_button.clicked.connect(lambda: self._save(SAVE))
        self.send_button: QPushButton | None = None
        if can_send:
            self.send_button = buttons.addButton(
                "Save and send", QDialogButtonBox.ButtonRole.AcceptRole
            )
            self.send_button.setToolTip(
                "Also send the corrected version to everyone who gets this recording's message."
            )
            self.send_button.clicked.connect(lambda: self._save(SAVE_AND_SEND))
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.setLayout(root)
        self._refresh()

    def _refresh(self) -> None:
        changed = self.edit.toPlainText().strip() not in ("", self.tidied.strip())
        self.save_button.setEnabled(changed)
        if self.send_button is not None:
            self.send_button.setEnabled(changed)

    def _save(self, result: int) -> None:
        self.corrected = self.edit.toPlainText().strip()
        cleanup.add_correction(self.heard, self.tidied, self.corrected)
        self.done(result)
