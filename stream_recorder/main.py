"""Stream Recorder - record a live church stream on a schedule."""

import os
import sys

from PyQt6.QtCore import QLockFile
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.main_window import MainWindow
from core.job import store_path


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Stream Recorder")
    app.setOrganizationName("AudioProcessor")
    app.setStyle("Fusion")

    # Two copies would each record every job and overwrite each other's queue.
    folder = os.path.dirname(store_path())
    os.makedirs(folder, exist_ok=True)
    lock = QLockFile(os.path.join(folder, "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(
            None, "Stream Recorder", "Stream Recorder is already running."
        )
        return

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
