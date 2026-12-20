"""Transcription Studio — Transcribe audio, identify speakers, generate video."""

import argparse
import sys
from PyQt6.QtWidgets import QApplication
from app.main_window import MainWindow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project", nargs="?", help="project .json to open")
    parser.add_argument("--at", type=float, default=0.0, help="seconds to jump to")
    parser.add_argument("--transcribe", metavar="AUDIO",
                        help="transcribe a file without opening a window")
    args = parser.parse_args()

    if args.transcribe:
        from transcription.headless import transcribe_file
        sys.exit(transcribe_file(args.transcribe))

    app = QApplication(sys.argv)
    app.setApplicationName("Transcription Studio")
    app.setOrganizationName("AudioProcessor")
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    if args.project:
        window.transcribe_tab.load_project(args.project, args.at)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
