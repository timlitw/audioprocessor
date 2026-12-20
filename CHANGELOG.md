# Changelog

## [0.13.0] - 2026-12-20

### Added
- **Correct Claude's version (Stream Recorder):** select a row and click **Correct...** to fix what Claude wrote. Claude is shown your last 5 corrections each time, as examples of how you want it written. **Save and send** also sends the fixed version to the same people, marked as a correction.
- **Change Claude's instructions (Stream Recorder):** **Instructions and corrections...** in Message Settings shows exactly what Claude is told and lets you change it, with **Reset to default**. It also lists the saved corrections so a bad one can be deleted.

### Fixed
- The setup steps for Claude in Message Settings showed HTML tags instead of a list, and the end of the Claude and Telegram steps was cut off.

---

## [0.12.0] - 2026-12-20

### Added
- **Weekly recordings (Stream Recorder):** "Repeat every week" moves a row to the next week after each run, including one that failed or was missed, and keeps the same local time across daylight saving changes.
- **Listen for words (Stream Recorder):** set words or phrases per recording. When it stops, Transcription Studio transcribes it in the background and the row shows when they were said. The Transcript button opens the result at the first match.
- **End at (Stream Recorder):** words or phrases that mark where that part is over. A song being given out ("let's open with 366") also ends it. The row shows start and end times, and the log shows the text in between.
- **Send the text (Stream Recorder):** the part between "Listen for" and "End at" can be sent by email, Telegram, or both after each recording. If there's nothing to send, a short message says why. A message that fails shows the reason in its row, and **Send** tries again without repeating the ones that arrived. The email password and bot token are kept in the Windows credential store.
- **Tidy up with Claude (Stream Recorder, optional):** with a Claude API key in Message Settings, Claude keeps just the announcements and leaves out the thinking out loud. The word-for-word text can still follow underneath. "Notes for Claude" are read every time, for things like words the computer gets wrong. If Claude can't be reached, the word-for-word text is sent with a line saying why.
- **Setup instructions in Stream Recorder:** a Help window, and steps beside the settings they're about.
- Option to open Stream Recorder at Windows sign-in, and a guard against running two copies at once.
- Transcription Studio accepts a project file to open, and `--transcribe <audio>` to transcribe without a window.

### Fixed
- **A stream that goes dead no longer leaves Stream Recorder running.** The silence and maximum-length limits now use real time when no data is arriving; before, both stopped counting. Audio is also written to disk as it arrives.
- Stream Recorder now blocks sleep while a recording is waiting, not only once one has started.
- Background transcription uses English and skips silence. A stream that was muted at the start could be transcribed in the wrong language.
- Editing a finished recording whose time is past no longer starts it recording again.

---

## [0.11.0] - 2026-09-20

### Added
- **Selection gain nudges (Audio Processor):** Effects menu, or Ctrl+Up / Ctrl+Down to move the selected region 1 dB louder or quieter, Ctrl+Shift+Up / Ctrl+Shift+Down for 0.5 dB steps. The selection stays selected between nudges so you can adjust, listen, and adjust again; the running total is shown in the selection readout and each nudge is a separate undo step.

### Fixed
- **The waveform no longer jumps back to a full-file view after every edit.** Cutting from the middle of a long recording now keeps your zoom level and scroll position intact, instead of zooming all the way out and making you find your place again. Applies to delete, keep, undo, redo, normalize, fades and noise reduction. After a cut the playhead now lands on the cut point, so you can play straight away to hear the splice.
- Selections now survive effects that don't change the length (normalize, fades, noise reduction), so a second effect can be applied to the same region without reselecting it. Noise reduction in particular required a selection and then immediately discarded it.
- **Undoing a fade no longer corrupts the audio.** In-place edits and deletions were stored identically in the undo history, so undoing a fade re-inserted the faded region instead of replacing it, making the file longer each time. Redo of an in-place effect also now re-applies it correctly.
- Edits no longer freeze the interface while the waveform cache rebuilds. The rebuild is now cancellable and runs in the background, and the waveform keeps its existing detail instead of blanking out.

---

## [0.10.0] - 2026-09-19

### Added
- **Stream Recorder (new tool):** records live Listen To Church streams to MP3 on a schedule, for churches whose sound tech can't make a recording themselves. Enter the stream URL, the church's service time and their time zone; it connects early, detects when the audio actually starts, and stops after a set period of silence.
  - Multiple concurrent recordings across different streams and time zones, including overlapping services. Each row shows its own live status.
  - The scheduled list is saved to disk and survives closing the app or rebooting. A recording whose time passed while the app was closed is marked missed rather than started late.
  - The silence timer arms only after audio is first heard, so pre-service dead air can never end a recording early.
  - Hard-stop maximum length as a backstop, plus a per-job retry window for a stream that isn't up yet at start time.
  - Warns when a long recording still has a short silence setting, which would otherwise end an all-day meeting at the first break.
  - Streams are copied to MP3 rather than re-encoded, so there is no quality loss.
  - Blocks system sleep while anything is scheduled or running.
- Stream Recorder is included in the Windows installer alongside Audio Processor and Transcription Studio.

---

## [0.9.0] - 2026-08-29

### Added
- **Transcription Studio export formats:** File → Export Transcript now writes Word (.docx), Rich Text (.rtf), Markdown (.md), plain text (.txt), or subtitles (.srt). An options dialog chooses whether timestamps, speaker names (shown as headers until the speaker changes), and Singing sections are included; choices are remembered.
- **Transcription Studio multi-line type change:** select several lines (e.g. a whole song), right-click inside the selection → "Set type (N lines)" applies Speech/Singing/Silence to all of them at once.

### Fixed
- Transcription Studio project .json files are now always written and read as UTF-8 (older files in the Windows default encoding still load).

---

## [0.8.1] - 2026-05-29

### Fixed
- **Unsaved-changes guard:** Closing the Audio Processor window with unsaved edits now prompts Save / Discard / Cancel instead of silently discarding them. "Save" exports in the source file's format (MP3 with bitrate dialog, else WAV); a cancelled save aborts the close so edits are never lost.

---

## [0.8.0] - 2026-04-13

### Added
- **Installer:** Inno Setup installer (`AudioProcessor-Setup-v0.8.0.exe`) bundles both apps with Start Menu shortcuts and optional desktop icons
- **Build:** `python build.py both --installer` produces zips + installer in one command

### Changed
- TranscriptionStudio bundle is smaller — excludes unused `paramiko`, `cryptography`, `bcrypt`, `nacl`
- Build subprocess now sets `PYTHONDONTWRITEBYTECODE=1` to work around a PyInstaller modulegraph crash on Python 3.13 when scanning freshly-written `.pyc` files

---

## [Unversioned] - 2026-04-06 to 2026-04-07

> Work shipped as zip builds after 0.3.0 without a version bump. There were no 0.4–0.7 releases — the next version was 0.8.0. Reconstructed from git history.

### Added
- **Aurora and Candlelight backgrounds:** two new procedural video backgrounds (Warm Bokeh removed — too dark)
- **Long-segment splitting:** when Whisper produces one long segment (25s, 30+ words), post-processing slides a window across the words, matches each chunk against the lyrics library, and splits it into separate correctly-timed segments; unmatched chunks are kept in ~8-word pieces
- **Word count ratio check:** lyrics matcher rejects matches that would cram long lyrics into short segments (input > lyrics × 1.8), and re-splits matched segments where the match covers less than 60% of the original words
- macOS listed as a supported platform in the README

### Changed
- **Anchor-based word alignment:** word timing now uses exact word matches as anchors and interpolates between them (falls back to even distribution when <30% of words match) — replaces the SequenceMatcher approach that produced negative durations and cramped timing
- **Save as Song** breaks lines longer than 10 words at punctuation into 6–10 word phrases, so saved lyrics match Whisper's natural segmentation

### Fixed
- Lyrics dedup bug in segment timing that truncated non-duplicate text
- Video timing: duplicate lyrics removed and word timing rebuilt when segments are merged

---

## [0.3.0] - 2026-04-06

### Added — Lyrics Matching System
- **Lyrics library:** Scans `.md`/`.txt` files from configurable lyrics directory (default: `~/OneDrive/Music/lyrics`)
- **Auto-detect during transcription:** Automatically identifies known songs and replaces Whisper's garbled words with correct lyrics, preserving word-level timestamps
- **Sequential song tracking:** Once a song is detected, follows along line-by-line through the performance, handling verse/chorus order
- **Chorus loopback:** Repeated choruses are matched correctly regardless of how many times they're sung
- **Manual "Match Lyrics":** Right-click any segment to force a lyrics lookup with confirmation dialog
- **Sequential approval flow:** After approving a match, automatically proposes the next line with Yes/No/Cancel and "Approve all remaining" checkbox
- **"Save as Song...":** Select segments, right-click to save corrected lyrics to the library for future auto-matching; auto-groups into sections based on timing gaps
- **"Group Song Lines":** Merges consecutive matched lyrics into 2-3 line chunks (like church projector slides), respecting verse/chorus section boundaries
- **Post-transcription cleanup:** After transcription, automatically re-matches fragmented segments and groups lyrics into display-friendly chunks
- **Word alignment:** Maps Whisper's timestamps onto correct lyrics words using sequence alignment, ensuring video text sync even when word counts differ
- **Lyrics matcher v2 (word-level):** New matching engine that flattens all Whisper words into a single stream and aligns against full song lyrics word-by-word, then splits into segments at line boundaries — more accurate than segment-level matching
- V2 matcher wired into post-transcription pipeline as the primary matching approach
- Error handling for matcher pipeline failures (graceful fallback instead of crash)

### Changed
- **Whisper models:** Removed tiny/base models, added large-v3 (best quality); default changed to medium
- **Whisper settings:** Added `condition_on_previous_text=False` and `no_speech_threshold=0.6` to prevent looping on music
- **Multi-select in transcript table:** Changed from single to extended selection for selecting song segments
- **Inline editing:** Edit field now has visible blue border, larger font, and row expands when editing for better visibility
- **Review workflow:** After editing a segment while paused, playback auto-resumes from that segment

### Added — Export & Distribution
- **Export Transcript:** File → Export Transcript saves plain text with timestamps (`[MM:SS.mm] text`)
- **Build system:** `build.py` script with `audio_processor.spec` and `transcription_studio.spec`
- **Two separate distributions:** AudioProcessor (~112 MB zip) and TranscriptionStudio (~208 MB zip)
- **onedir mode:** Fast startup, distributed as zip folders (extract and run)

### Fixed
- Video preview now includes singing-type segments (was skipping them)
- Cross-project import hack replaced with clean local copy of `file_io.py` in transcription_studio

---

## [0.2.0] - 2026-04-05

### Added — Transcription Studio (Tool 2)
- **New app:** Transcription Studio with two tabs (Transcribe + Video)
- **Whisper transcription:** Local speech-to-text using faster-whisper, no cloud API needed
- **Word-level timestamps:** Every word timed for precise video sync
- **Model selector:** Choose tiny/base/small/medium Whisper models
- **Live transcription:** Segments appear in real-time as Whisper processes
- **Editable transcript table:** Double-click text to correct mistakes
- **Sticky speaker names:** Double-click Speaker column to name who's talking; carries forward until next change
- **Segment editing:** Right-click to split, merge, delete, or change type (speech/singing/silence)
- **Segment playback:** Click any row to hear it, Tab replays current, Enter jumps to next
- **Save/load projects:** JSON file saved alongside audio with matching filename
- **Background change triggers:** Right-click a segment to switch the video background at that point (procedural or custom image)
- **5 procedural backgrounds:** Warm Bokeh (animated light orbs), Starfield (twinkling), Gradient Sweep (color shifts), Waves (ocean animation), Solid Dark
- **Custom image backgrounds:** Single static image or multiple images as slideshow with crossfade
- **4 text display styles:** Sentence at a Time, Subtitle (Bottom), Word-by-Word Highlight, Scroll Up
- **Speaker names in video:** Shown at top center the entire time that speaker is active, color-coded
- **Singing display:** Music note decorations for singing segments
- **Auto-scaling text:** Font size adjusts to fit long segments without cutoff
- **Text outline rendering:** Clean readability over any background
- **Video preview with audio:** See and hear the video before rendering
- **Snapshot preview:** Render a single frame to check the look
- **Render to MP4:** H.264 + AAC in MP4 container, resolution picker (720p/1080p/4K)
- **Universal playback:** Output plays in Windows Media Player, VLC, YouTube, Telegram, WhatsApp, Android
- **Fast-start encoding:** `-movflags +faststart` for web streaming

### Fixed
- MP4 encoding now uses `yuv420p` pixel format for universal compatibility (fixes 0x80004005 error in WMP)
- Text no longer cut off at bottom of video frames
- Text artifacts from bokeh orbs rendering over text eliminated
- Speaker name no longer clips at top of frame
- Speaker name stays visible entire time (was only showing for 3 seconds)
- Re-transcription now clears previous segments instead of appending

---

## [0.1.0] - 2026-04-04

### Added — Audio Processor (Tool 1)
- Initial release — all core features working
- **File I/O:** Open WAV, MP3, FLAC, OGG, AIFF, M4A, WMA, AAC files
- **Waveform display:** Multi-resolution peak cache, dark theme (green on dark gray), time ruler
- **Zoom & scroll:** Ctrl+scroll to zoom on cursor, zoom buttons, Fit, Zoom to Selection
- **Playback:** Play/pause (Space), stop, auto-scroll playhead, play from cursor or selection
- **Cursor & selection:** Single click places cursor, click-drag selects region
- **Editing:** Delete selection, Keep selection, Select All with full undo/redo (Ctrl+Z / Ctrl+Shift+Z)
- **Find Performance Start:** Automatic detection of where the actual event begins after pre-show dead time
- **Normalize:** Peak or RMS normalization with configurable target level
- **Fade in/out:** Configurable duration fades
- **Noise reduction:** Spectral subtraction (capture noise profile from quiet section, then apply) with strength/floor controls
- **Hum removal:** 50/60 Hz electrical hum notch filter with harmonics
- **Export:** MP3 (128-320 kbps quality picker) and WAV
- **Settings persistence:** Recent files list, last directory remembered between sessions
- **Drag and drop:** Drop audio files onto the window to open
- **About dialog:** Open-source library disclosure
- **Keyboard shortcuts:** Space (play/pause), Home/End (navigate), Del (delete selection), Ctrl+O/S/Z/Shift+Z/A
- **Bundled ffmpeg** via imageio-ffmpeg — no system install required
