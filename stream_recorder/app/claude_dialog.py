"""Change what Claude is told, and look over the corrections it is shown."""

from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QGroupBox, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from core import cleanup
from core.messages import Settings


class ClaudeDialog(QDialog):
    """Changes `settings.tidy_prompt` on OK; the caller saves the settings.

    Deleted corrections are saved on OK too.
    """

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Claude's Instructions and Corrections")
        self.setMinimumSize(760, 720)
        self.settings = settings
        self.corrections = cleanup.load_corrections()

        root = QVBoxLayout()

        # --- instructions -------------------------------------------------
        prompt_box = QGroupBox("Instructions")
        prompt_layout = QVBoxLayout()
        intro = QLabel(
            "Claude is told this every time, before your notes, your corrections and "
            "the new transcript."
        )
        intro.setWordWrap(True)
        prompt_layout.addWidget(intro)
        self.prompt_edit = QPlainTextEdit(
            settings.tidy_prompt or cleanup.DEFAULT_INSTRUCTIONS
        )
        prompt_layout.addWidget(self.prompt_edit, 1)
        reset_row = QHBoxLayout()
        reset = QPushButton("Reset to default")
        reset.clicked.connect(
            lambda: self.prompt_edit.setPlainText(cleanup.DEFAULT_INSTRUCTIONS)
        )
        reset_row.addWidget(reset)
        reset_row.addStretch()
        prompt_layout.addLayout(reset_row)
        prompt_box.setLayout(prompt_layout)
        root.addWidget(prompt_box, 3)

        # --- corrections --------------------------------------------------
        fixes_box = QGroupBox("Corrections")
        fixes_layout = QVBoxLayout()
        fixes_intro = QLabel(
            f"Made with Correct... in the main window. Claude is shown the last "
            f"{cleanup.EXAMPLES}. Delete any that would teach it the wrong thing."
        )
        fixes_intro.setWordWrap(True)
        fixes_layout.addWidget(fixes_intro)
        self.fix_list = QListWidget()
        self.fix_list.currentRowChanged.connect(self._show_fix)
        fixes_layout.addWidget(self.fix_list, 1)
        self.fix_view = QPlainTextEdit()
        self.fix_view.setReadOnly(True)
        fixes_layout.addWidget(self.fix_view, 1)
        delete_row = QHBoxLayout()
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._on_delete)
        delete_row.addWidget(self.delete_button)
        delete_row.addStretch()
        fixes_layout.addLayout(delete_row)
        fixes_box.setLayout(fixes_layout)
        root.addWidget(fixes_box, 3)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self.setLayout(root)
        self._show_list()

    def _show_list(self) -> None:
        self.fix_list.clear()
        shown = len(self.corrections) - cleanup.EXAMPLES
        for index, fix in enumerate(self.corrections):
            first = fix["corrected"].splitlines()[0] if fix["corrected"] else ""
            label = f"{fix.get('saved', '').replace('T', ' ')}   {first}"
            if index < shown:
                label += "   (no longer shown to Claude)"
            item = QListWidgetItem(label)
            item.setToolTip(fix["corrected"])
            self.fix_list.addItem(item)
        if self.corrections:
            self.fix_list.setCurrentRow(len(self.corrections) - 1)
        self._show_fix(self.fix_list.currentRow())

    def _show_fix(self, row: int) -> None:
        self.delete_button.setEnabled(row >= 0)
        if row < 0:
            self.fix_view.setPlainText("No corrections yet.")
            return
        fix = self.corrections[row]
        self.fix_view.setPlainText(
            f"Heard:\n{fix['heard']}\n\nClaude wrote:\n{fix.get('claude', '')}\n\n"
            f"Corrected to:\n{fix['corrected']}"
        )

    def _on_delete(self) -> None:
        row = self.fix_list.currentRow()
        if row >= 0:
            del self.corrections[row]
            self._show_list()

    def _on_ok(self) -> None:
        prompt = self.prompt_edit.toPlainText().strip()
        if not prompt:
            QMessageBox.warning(
                self, "Stream Recorder",
                "The instructions can't be empty. Click Reset to default to start again.",
            )
            return
        # Saving nothing for the default lets a later version improve it.
        self.settings.tidy_prompt = (
            "" if prompt == cleanup.DEFAULT_INSTRUCTIONS.strip() else prompt
        )
        try:
            cleanup.save_corrections(self.corrections)
        except OSError as exc:
            QMessageBox.critical(self, "Stream Recorder", f"Could not save.\n\n{exc}")
            return
        self.accept()

