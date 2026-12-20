"""Transcribe one file without a window, for Stream Recorder.

Saves the usual project file beside the audio. Lyrics matching is skipped so
it can't replace spoken words. A windowed exe has no stderr, so a failure is
written to <audio name>.error.txt instead.
"""

from pathlib import Path

from audio.file_io import load_audio
from core.project import Segment, TranscriptProject, Word
from core.settings import get_whisper_model
from transcription.whisper_worker import WhisperWorker


def transcribe_file(audio_path: str) -> int:
    """Returns a process exit code."""
    error_file = Path(audio_path).with_suffix(".error.txt")
    error_file.unlink(missing_ok=True)
    try:
        _transcribe(audio_path)
    except Exception as e:
        error_file.write_text(str(e), encoding="utf-8")
        return 1
    return 0


def _transcribe(audio_path: str) -> None:
    project = TranscriptProject()
    data, sample_rate = load_audio(audio_path)
    project.new_project(audio_path, len(data) / sample_rate, sample_rate)
    del data

    if Path(project.get_transcript_path()).exists():
        raise RuntimeError("A transcript already exists for this recording.")

    errors = []

    def add_segment(seg: dict):
        project.segments.append(Segment(
            id=len(project.segments) + 1,
            type="speech",
            start=seg["start"],
            end=seg["end"],
            text=seg["text"],
            words=[Word(**w) for w in seg["words"]],
            confidence=seg["confidence"],
        ))

    # A stream is often muted until the service starts. Left to itself, Whisper
    # guesses the language from that silence and gets the whole file wrong.
    worker = WhisperWorker(
        audio_path, get_whisper_model(), language="en", skip_silence=True
    )
    worker.segment_ready.connect(add_segment)
    worker.error.connect(errors.append)
    worker.run()        # directly, on this thread - there is no UI to keep alive

    if errors:
        raise RuntimeError(errors[0])
    project.save()
