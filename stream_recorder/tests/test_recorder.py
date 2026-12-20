"""A stream that goes dead mid-recording must still stop, and keep what it got."""

import http.server
import subprocess
import threading
import time

import pytest
from PyQt6.QtCore import QCoreApplication, Qt

from core.ffmpeg_manager import get_ffmpeg_path
from core.recorder import Recorder, RecordingJob


@pytest.fixture
def dead_stream():
    """Serves 12 s of tone, then holds the connection open and sends nothing."""
    mp3 = subprocess.run(
        [get_ffmpeg_path(), "-v", "error", "-f", "lavfi", "-i", "sine=440:duration=12",
         "-b:a", "128k", "-f", "mp3", "-"],
        capture_output=True, check=True,
    ).stdout
    release = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.end_headers()
            try:
                for i in range(0, len(mp3), 8000):
                    self.wfile.write(mp3[i:i + 8000])
                    time.sleep(0.2)
                release.wait(120)
            except OSError:
                pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/live.mp3"
    release.set()
    server.shutdown()


@pytest.mark.parametrize("silence, longest, expected", [
    (5, 600, "stopped after 5 seconds of silence"),
    (0, 12, "max duration reached"),
])
def test_dead_stream_stops_and_keeps_audio(dead_stream, tmp_path, silence, longest, expected):
    app = QCoreApplication.instance() or QCoreApplication([])
    out = tmp_path / "out.mp3"
    reasons = []
    recorder = Recorder(RecordingJob(dead_stream, str(out), longest, silence, -40.0))
    recorder.done.connect(
        lambda reason, path: reasons.append(reason), Qt.ConnectionType.DirectConnection
    )
    recorder.start()
    stopped = recorder.wait(60000)
    if not stopped:
        recorder._proc.kill()
        recorder.wait()
    assert stopped
    assert reasons == [expected]
    assert out.stat().st_size > 11 * 16000      # 12 s at 128 kb/s, less a frame or two
