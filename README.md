# Audio Processor + Transcription Studio + Stream Recorder

Three free tools for sound techs who record live performances at churches, weddings, and events.

## The Problem

You had a singing service or program or wedding. The soundman has other duties at church so he gets there, turns the speaker system on, and the stream is started.

Now family or others want to listen and the file from Listen To Church has 30-60 minutes of either dead space or the sounds of people being ushered into place. The folks that get the audio file do not know where the actual event starts.

## The Solution: Three Tools

### Tool 1: Audio Processor
The **quick tool** for Sunday morning. Open the recording, find where the event starts, trim the dead time, clean up the audio, export as MP3. Done in 5 minutes, file goes out to the congregation.

### Tool 2: Transcription Studio
The **sit-down tool** for when you have time. Transcribe the audio (runs locally, no cloud, no cost), name the speakers, edit the transcript, then generate a shareable video with ambient backgrounds, speaker names, and synced text -- ready for YouTube or the church website.

### Tool 3: Stream Recorder
The **catch-it-live tool**. Someone calls and asks for a recording of their service, but their sound tech doesn't know how or doesn't have time. Set their stream URL, their service time and their time zone, and your computer records it for them -- starting before the service, noticing when the audio actually begins, and stopping on its own when the stream goes quiet.

---

# Tool 1: Audio Processor

## Features

- **Open any audio format** -- WAV, MP3, FLAC, OGG, AIFF, M4A, WMA, AAC
- **Waveform display** -- zoom, scroll, click to place cursor, drag to select
- **Playback** -- play from cursor, play just a selection, keyboard shortcuts
- **Find Performance Start** -- automatically detects where the real event begins after the pre-show dead time
- **Cut & trim** -- delete selections, keep only a selection, full undo/redo
- **Normalize volume** -- make quiet recordings louder (peak or RMS)
- **Fade in/out** -- smooth fades at the start and end
- **Noise reduction** -- remove background hiss, HVAC hum, ambient noise
- **Hum removal** -- 50/60 Hz electrical hum and harmonics
- **Export to MP3** -- choose quality from 128-320 kbps
- **Dark theme** -- easy on the eyes, Audition-style compact layout

## Quick Start

### Requirements

- Python 3.12 or newer
- Windows 10/11 or macOS

### Install

```bash
git clone https://github.com/timlitw/audioprocessor.git
cd audioprocessor
pip install -r requirements.txt
```

The `imageio-ffmpeg` package bundles ffmpeg automatically -- no separate install needed.

### Run

```bash
python main.py
```

## How to Use the Audio Processor

### Opening a File

- **File > Open** (or Ctrl+O) to browse for an audio file
- Or **drag and drop** a file onto the window
- Recent files are remembered under **File > Recent Files**

### Navigation

- **Scroll wheel** -- scroll through the waveform
- **Ctrl + scroll wheel** -- zoom in/out centered on your mouse
- **Zoom +/-/Fit buttons** in the toolbar or transport bar
- **Home/End keys** -- jump to start/end of the file

### Playback

- **Single click** on the waveform to place the cursor
- **Space** -- play from cursor position (or pause if playing)
- **Click and drag** to select a region, then **Space** to play just that section

### Editing

1. **Select a region** by clicking and dragging on the waveform
2. **Delete** (or Del key) -- removes the selected section
3. **Keep** -- keeps only the selected section, deletes everything else
4. **Ctrl+Z** -- undo, **Ctrl+Shift+Z** -- redo
5. Right-click the waveform for a context menu with these options

### Finding Where the Performance Starts

This is the main reason this tool exists:

1. Open your recording
2. Click **"Find Start"** in the toolbar (or Effects > Find Performance Start)
3. The app analyzes the audio and finds where the actual event begins
4. It asks if you want to select the pre-show dead time for deletion
5. Click **Yes**, review the selection, then hit **Delete**

### Making Quiet Parts Louder (Normalize)

1. Select the quiet section (like the vows at a wedding)
2. **Effects > Normalize** (or click **Normalize** in the toolbar)
3. Choose **Peak** normalization and set target to **-1 dB**
4. Click Normalize

Or to normalize the entire recording, press **Ctrl+A** first to select all.

### Removing Background Noise

1. First, **select a section that is ONLY noise** (no talking or music -- the pre-show silence works great)
2. Click **Noise Reduce** in the toolbar (or Effects > Noise Reduction)
3. Click **"Capture Noise Profile from Selection"**
4. Now select the region you want to clean (or Ctrl+A for the whole file)
5. Open Noise Reduction again, adjust strength if needed, click **Apply**

For electrical hum (HVAC, buzzing), check **"Remove electrical hum"** and pick 60 Hz (US) or 50 Hz (EU).

### Adding Fades

- **Effects > Fade In** -- smoothly fades in the beginning (set duration in seconds)
- **Effects > Fade Out** -- smoothly fades out the ending

### Saving

- **File > Save as MP3** (Ctrl+S) -- pick quality from 128-320 kbps
- **File > Save as WAV** -- lossless, larger file

### Typical Audio Processor Workflow

1. Open the recording
2. Click **Find Start** to locate where the event begins
3. Delete the pre-show dead time
4. Listen through, select and delete any dead spots or mistakes
5. Select a noise-only section, capture the noise profile
6. Select all (Ctrl+A), apply noise reduction
7. Normalize the volume
8. Add a fade in at the start and fade out at the end
9. Save as MP3

### Audio Processor Keyboard Shortcuts

| Key | Action |
|-----|--------|
| Ctrl+O | Open file |
| Ctrl+S | Save as MP3 |
| Space | Play / Pause |
| Home | Go to start |
| End | Go to end |
| Del | Delete selection |
| Ctrl+A | Select all |
| Ctrl+Z | Undo |
| Ctrl+Shift+Z | Redo |
| Ctrl+= | Zoom in |
| Ctrl+- | Zoom out |
| Ctrl+0 | Zoom to fit |

---

# Tool 2: Transcription Studio

A two-tab app for transcribing audio and generating shareable videos.

## Features

### Transcribe Tab
- **Whisper transcription** -- runs locally on your machine, no internet or API key needed
- **Model options** -- small, medium (default), or large-v3 for best accuracy
- **Word-level timestamps** -- every word is timed for precise video sync
- **Editable transcript** -- double-click any text to correct mistakes
- **Review workflow** -- play through the transcript, pause to edit, auto-resumes after corrections
- **Speaker names** -- double-click the Speaker column to name who's talking; the name carries forward until the next change
- **Segment controls** -- right-click to split, merge, delete segments or mark sections as singing
- **Click any segment** to hear it play back
- **Tab** replays the current segment, **Enter** jumps to the next one
- **Background triggers** -- right-click a segment to change the video background at that point (choose a procedural style or pick an image)
- **Save/load projects** -- saves as a JSON file next to the audio (same name), pick up where you left off
- **Export transcript** -- File → Export Transcript saves Word (.docx), Rich Text (.rtf), Markdown (.md), plain text (.txt), or subtitles (.srt), with options for timestamps, speaker headers, and Singing sections

### Lyrics Matching
- **Lyrics library** -- put `.md` or `.txt` files with song lyrics in a folder (default: `~/OneDrive/Music/lyrics`)
- **Auto-detect during transcription** -- known songs are automatically identified and corrected with the real lyrics
- **Sequential tracking** -- once a song is detected, follows along line-by-line, handling repeated choruses
- **Manual matching** -- right-click any segment → "Match Lyrics" to force a lookup with approval flow
- **Save as Song** -- select corrected segments, right-click → "Save as Song" to add to the library for future use
- **Section-aware grouping** -- matched lyrics are grouped into 2-3 line chunks respecting verse/chorus boundaries
- **Lyrics file format:**
  ```
  # Song Title
  ## Verse 1
  First line of verse one
  Second line of verse one

  ## Chorus
  First line of chorus
  Second line of chorus
  ```

### Video Tab
- **5 procedural backgrounds** -- Warm Bokeh (ambient light orbs), Starfield, Gradient Sweep, Waves, Solid Dark
- **Custom backgrounds** -- pick one image (static) or multiple images (slideshow with crossfade)
- **4 text display styles:**
  - Sentence at a Time -- one sentence centered, fades between segments
  - Subtitle (Bottom) -- classic subtitle look with dark background box
  - Word-by-Word Highlight -- current word highlighted in yellow as it's spoken
  - Scroll Up -- teleprompter style, text scrolls upward
- **Speaker names** -- shown at top center when the voice changes, color-coded
- **Singing sections** -- displayed with music note decorations
- **Preview with audio** -- see and hear how the video will look before rendering
- **Snapshot** -- render a single frame to check the look
- **Render to MP4** -- H.264 + AAC, plays in Windows Media Player, ready for YouTube
- **Resolution picker** -- 720p, 1080p, or 4K

## Install Transcription Studio

```bash
cd transcription_studio
pip install -r requirements.txt
```

This installs `faster-whisper` for transcription. The Whisper model downloads automatically on first use (~500MB for small, ~1.5GB for medium, ~3GB for large-v3).

### Standalone Executable

Pre-built Windows executables are available -- no Python install needed. Download the zip, extract, and double-click `TranscriptionStudio.exe`.

### Run

```bash
cd transcription_studio
python main.py
```

## How to Use the Transcription Studio

### Transcribing

1. Click **Open Audio** and select your cleaned MP3 (from the Audio Processor)
2. Choose a **model size** -- "small" is fastest, "medium" is a good balance (default), "large-v3" is most accurate
3. Click **Transcribe** -- segments appear live as Whisper processes the audio
4. When done, review the transcript and fix any mistakes

### Editing the Transcript

![Transcribe tab tips](docs/images/transcribe-tab-tips.png)

- **Speaker names carry down** -- set a speaker once and it applies to every line below until you set it again
- **Mark a whole song at once** -- select all the lines of the song, right-click inside the selection, and choose **Set type → Singing**
- **Play from anywhere** -- highlight any line and click **Play** to play from there

- **Double-click the Text column** to fix words Whisper got wrong
- **Double-click the Speaker column** to name who's talking -- the name carries forward to all segments below until you change it again
- **Right-click a segment** for more options:
  - Set type to Speech, Singing, or Silence (applies to all selected lines when you right-click inside a selection)
  - Split a segment at the midpoint
  - Merge with the previous or next segment
  - Delete a segment
  - Set a background change at that point
- **Tab** = replay the current segment (useful while editing)
- **Enter** = move to the next segment and play it

### Setting Up Background Changes

If you're using custom images or want to switch styles during the video:

1. Right-click a segment where you want the background to change
2. Choose **Set Background Change Here**
3. Pick a procedural background (Warm Bokeh, Starfield, etc.) or **Choose Image...**
4. The BG column shows a marker where changes happen
5. That background stays until the next change point

### Generating the Video

1. Switch to the **Video tab**
2. Choose your **background** -- procedural, custom image, or the triggers you set in the transcript
3. Choose your **text style** -- Sentence at a Time, Subtitle, Word-by-Word, or Scroll Up
4. Choose your **resolution** -- 720p, 1080p, or 4K
5. Click **Snapshot** to preview a single frame
6. Click **Preview with Audio** to see and hear a live preview
7. Click **Render MP4** to create the final video file

The output MP4 plays in Windows Media Player and is ready to upload to YouTube, Facebook, or your church website.

### Using the Lyrics Library

1. Create a folder for lyrics (default: `~/OneDrive/Music/lyrics`)
2. Add `.md` files with song lyrics using the `# Title` / `## Section` format
3. When you transcribe, known songs are **automatically corrected** with the right lyrics
4. For songs not in the library: correct the transcript manually, select the song segments, right-click → **Save as Song**
5. Next time that song appears in any recording, it will be auto-matched

### Typical Transcription Studio Workflow

1. Open the cleaned audio from the Audio Processor
2. Transcribe with Whisper (medium model recommended)
3. Songs in your lyrics library are auto-corrected; review the results
4. Listen through, fix any remaining transcription errors
5. For new songs: correct manually, select segments, Save as Song
6. Name the speakers (Pastor, Reader, etc.)
7. Optionally set background change points
8. Switch to Video tab, pick style and background
9. Preview, then Render MP4
10. Export transcript (File → Export Transcript) if needed
11. Upload to YouTube or share the file

### Transcription Studio Keyboard Shortcuts

| Key | Action |
|-----|--------|
| Ctrl+O | Open audio file |
| Ctrl+S | Save project |
| Space | Play / Pause (or toggle video preview) |
| Tab | Replay current segment |
| Enter | Next segment and play |

---

# Tool 3: Stream Recorder

Records live Listen To Church streams to MP3 on a schedule. Several churches at
once, including services that overlap in different time zones.

Where Audio Processor cleans up a recording you already have, Stream Recorder is
how you get the recording in the first place -- for a church whose sound tech
can't make one.

## Features

- **Several at once** -- four churches in three time zones, overlapping, is fine.
  Each is an independent recording with its own settings and its own live status.
- **The list is saved** -- set up Saturday night, close the app, reboot, come back
  Sunday morning and everything is still queued
- **Waits for a late stream** -- if the sound tech hasn't started it yet, it keeps
  retrying for a window you choose instead of failing outright
- **Connects early** -- a head start (10 minutes by default) so you never clip the opening
- **Finds the real start** -- reports how far into the file the audio actually begins,
  so you know exactly where to trim in Audio Processor
- **Stops on silence** -- ends the recording after the stream goes quiet
- **Hard stop backstop** -- a maximum length, in case the stream never goes quiet
- **Keeps your computer awake** -- set a job up the night before and the machine
  won't sleep through it
- **Survives dropouts** -- reconnects automatically and keeps writing one file
- **No quality loss** -- the stream is already MP3, so it's copied through untouched

## Run

```bash
cd stream_recorder
python main.py
```

## How to Use the Stream Recorder

The window is a list of scheduled recordings. Each row shows one church and its
own live status. **Add**, **Edit** and **Remove** manage the list; **Start Now**
begins a selected recording immediately; **Stop** ends one early.

```
Church                   Starts                    Max     Status
Pleasant View Mennonite  Sun Sep 20, 9:50 AM CDT   2h30m   Recording 00:41:12 - audio began at 00:09:47
Shady Grove              Sun Sep 20, 9:00 AM EDT   2h      Waiting - starts in 3h 12m
Bethel Fellowship        Sun Sep 20, 10:30 AM PDT  8h      Done - audio starts at 00:09:47 - 41.2 MB
```

### Entering the stream

Paste the stream URL. It looks like this:

```
http://us-az-phoenix-14.listentochurch.com:8000/1240536.mp3
```

Click **Test** to confirm it's reachable -- worth doing when you set a job up the
night before.

Type the church name in the **Church** box. The URL only identifies the Icecast
server and the account number, so the name has to come from you. It becomes part
of the file name:

```
Pleasant-View-Mennonite_2026-09-20_0950.mp3
```

### Setting the time

Enter the time the service starts **in the church's own time zone**, then pick
that zone. The dialog shows both their time and yours:

```
Connects Sun Sep 20, 9:50 AM CDT  -  your time Sun Sep 20, 8:50 AM MDT
Hard stop at Sun Sep 20, 12:20 PM CDT (2h 30m max)
```

**Connect ... min early** is the head start. At the default of 10 minutes, a
10:00 AM service connects at 9:50.

**Keep trying for** covers a sound tech who starts the stream late. If the stream
isn't up when the recording is due, it retries every 20 seconds for this long
before giving up.

### Setting how it stops

Two independent rules, and whichever happens first wins:

- **Record at most** -- the hard stop, up to 12h 59m. Always set this; it's what
  saves you if the stream never goes silent.
- **Stop after N min of silence** -- the normal way a recording ends.

**Silence level** is the threshold below which audio counts as silence. The
default of -40 dB is safe for a typical stream. Lower it (toward -60) if a noisy
room keeps a recording running past the end of the service; raise it (toward -30)
if a quiet hall stops one too early.

> **The silence timer only starts once real audio has been heard.** The quiet
> before the service can never stop the recording, no matter how early you connect.

Audio has to hold for 20 seconds before it counts as the start, so a door closing
or someone testing a microphone during the dead air won't trigger it.

### Repeating every week

Tick **Repeat every week** and the row moves itself to the next week after each
recording, even if one fails or is missed. The app has to be open, so also tick
**Open Stream Recorder when I sign in to Windows** in the main window.

### Listening for a word

Type a word or phrase in **Listen for**, such as `announcement`, or several
separated by commas. When the recording stops, Transcription Studio transcribes
it in the background, and the row shows when the word was said:

```
Waiting - starts in 6d 23h  |  Last time: "announcement" at 00:14:21 (+2 more)
```

The log shows the words around each match.

**End at** is what gets said when that part is over, such as `liberty for
opening`. The first one after the listen-for word marks the end. A song being
given out ("let's open with 366") also ends it. The row then shows both times,
and the log shows everything said in between. If no ending is heard, it takes
five minutes and says so.

**Transcript** opens the recording in
Transcription Studio at the first match. Changing the word later searches the
same transcript again. Transcription Studio must be installed too, and a
recording with no audio is not transcribed. The first transcription downloads
the speech model (about 1.5 GB). Only English is supported.

### Sending it by email or Telegram

The part between **Listen for** and **End at** can be sent as text after every
recording. The app has the full steps under **Help**; in short:

1. Click **Message Settings** and fill in email, Telegram, or both. Email needs an
   SMTP server, address and password (Gmail and Yahoo need an app password;
   Outlook.com and Hotmail can't be used to send). Telegram needs a bot token from
   [BotFather](https://t.me/BotFather), and each person has to press Start on your
   bot before it can message them.
2. Use the test buttons.
3. In **Edit**, on the **After Recording** tab, choose who gets it. Send only to
   yourself for the first few weeks.

If the stream was down, there was no sound, or the word wasn't heard, a short
message says so instead. If a message can't be sent, the row says why; fix it and
click **Send**. The password and token are kept in the Windows credential store,
not in a file.

Announcements can include names, illnesses and addresses, and neither email nor
Telegram bot messages are fully private. Be careful who you add.

### Tidying it up with Claude (optional)

What the computer writes down includes the thinking out loud ("What Sunday is
it? Oh, it's potluck today"). With a Claude API key in **Message Settings**,
Claude keeps just the announcements:

```
Today is potluck. Everyone is welcome.
There will be no church this evening.
```

The word-for-word text follows underneath, unless you untick that. Get a key at
[console.anthropic.com](https://console.anthropic.com) (a separate account from
the Claude chat app; one announcement a week costs well under $1 a year) and
click **Try it**. Claude doesn't remember anything from week to week, so put
anything it should know in **Notes for Claude**, such as a word the computer
always gets wrong. If Claude can't be reached, the word-for-word text is sent
with a line saying why.

When Claude gets one wrong, select the row and click **Correct...**. Fix its
version and click **Save correction**, or **Save and send** to also send the
fixed version to the same people. Claude is shown your last 5 corrections each
time as examples of how you want it written. **Instructions and corrections...**
in Message Settings shows exactly what Claude is told, lets you change it (with
**Reset to default**), and lists the corrections so you can delete a bad one. With this on, the text also goes to Anthropic, the company
that makes Claude.

### Long meetings

For a 4-8 hour meeting, **raise the silence setting above the longest break you
expect** -- 45 minutes or so. At the default of 5 minutes the recording ends at
the first meal or recess. The dialog warns you when a long recording still has a
short silence setting.

### What you get

One MP3 per recording, covering everything from connect to stop -- including the
dead air at the front. Nothing is thrown away, because a trim you didn't want
can't be undone. The row and the log tell you where the service actually starts:

```
Pleasant View Mennonite: finished - stopped after 5 minutes of silence. 41.2 MB.
Trim point: audio starts 00:09:47 into the file.
```

Open that file in Audio Processor, go to that point, and trim.

### Typical Stream Recorder Workflow

1. Someone calls asking for a recording; get their stream URL and service time
2. **Add** -- paste the URL, type the church name, set their time and time zone
3. **Test** the stream to be sure it's reachable
4. Repeat for any other churches that week; overlapping times are fine
5. Leave the app running -- it connects, records and stops on its own
6. Open the finished MP3 in Audio Processor, trim to the reported start, export

### Notes

- The list is saved to disk, so it survives closing the app or rebooting.
- Your computer has to be **on and awake** when a recording is due. The app blocks
  sleep while anything is scheduled or running, but it can't wake a machine that
  is already asleep or powered off.
- If a recording's time passed while the app was closed, it's marked **missed**
  rather than started late. Select it and hit **Start Now** if the service is
  still going.
- The machine can be locked -- recording continues behind the lock screen.
- A 60-minute service at a typical 32-64 kb/s stream is roughly 15-30 MB. An
  8-hour meeting is 115-230 MB.

---

## Project Files

When you save a project, the files are kept together:

```
Your Recording.mp3          # Cleaned audio from Audio Processor
Your Recording.json         # Transcript, speakers, timing, background triggers
Your Recording.mp4          # Generated video (from Transcription Studio)
```

## Open Source Libraries

These tools are built with these open-source libraries:

- [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) -- GUI framework (GPL v3)
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) -- Speech recognition (MIT)
- [NumPy](https://numpy.org/) -- Numerical computing (BSD)
- [SciPy](https://scipy.org/) -- Signal processing (BSD)
- [soundfile](https://python-soundfile.readthedocs.io/) / libsndfile -- Audio I/O (BSD / LGPL)
- [sounddevice](https://python-sounddevice.readthedocs.io/) / PortAudio -- Audio playback (MIT)
- [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) / FFmpeg -- Media encoding (BSD / LGPL)

## License

Free to use and distribute.
