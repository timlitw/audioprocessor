"""The instructions shown in the app."""

from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

EMAIL_STEPS = """
<ol>
<li>Use an address that belongs to the church, or your own.</li>
<li><b>Gmail:</b> the server is <code>smtp.gmail.com</code>. Your normal password won't work.
Turn on 2-Step Verification, then make an
<a href="https://myaccount.google.com/apppasswords">app password</a> and paste it here.</li>
<li><b>Other providers:</b> search their help for "SMTP settings". Yahoo also needs an app
password. Outlook.com and Hotmail addresses can get messages, but can't send them from here.</li>
<li>Click <b>Send test to myself</b>.</li>
</ol>
The password is kept by Windows, not in a file.
"""

TELEGRAM_STEPS = """
<ol>
<li>In Telegram, open <a href="https://t.me/BotFather">BotFather</a> and send
<code>/newbot</code>. Give the bot a name, then a username ending in "bot".</li>
<li>BotFather replies with a token. Paste it here. Keep it private: anyone who has it can
send messages as your bot.</li>
<li>Click <b>Find people and groups</b>. A link to your bot appears.</li>
<li>Open the link and press <b>Start</b>. Each person who wants messages does the same, or
you add the bot to a group.</li>
<li>Click <b>Find people and groups</b> again within a day, pick yourself, and send a
test.</li>
</ol>
Anyone who finds the bot can press Start, but only those you choose get messages.
"""

CLAUDE_STEPS = """
Claude, an AI, can keep just the announcements and leave out the thinking out loud.
<ol>
<li>Sign up at <a href="https://console.anthropic.com">console.anthropic.com</a>. This
is a separate account from the Claude chat app.</li>
<li>Under <b>Billing</b>, add a few dollars of credit. One announcement a week costs
well under $1 a year.</li>
<li>Under <b>API keys</b>, create a key and paste it here. Keep it private.</li>
<li>Click <b>Try it</b>.</li>
</ol>
Claude remembers nothing from week to week, but it reads your notes and your last few
corrections every time. When it gets something wrong, select the row and click
<b>Correct...</b>. <b>Instructions and corrections...</b> changes what Claude is told.
If Claude can't be reached, the computer's text is sent as it is. The key is kept by
Windows, not in a file.
"""

_HELP = f"""
<h2>Getting the announcements sent to you each week</h2>
<p>Stream Recorder records your stream, Transcription Studio turns it into text, and the part
you want is sent by email or Telegram. It can be announcements on Sunday, or anything else that
starts and ends with the same words each time.</p>

<h3>Before you start</h3>
<ul>
<li>Transcription Studio has to be installed too. It comes in the same installer.</li>
<li>The computer has to be on, signed in and online, with Stream Recorder open. Tick
<b>Open Stream Recorder when I sign in to Windows</b> in the main window. Stream Recorder keeps
the computer awake while a recording is waiting, but closing a laptop's lid can still put it to
sleep.</li>
<li>The first transcription downloads about 1.5 GB, so do a trial run ahead of time. A
30-minute recording can take several minutes or more to transcribe, depending on the
computer. Only English works.</li>
</ul>

<h3>1. Add the recording</h3>
<ol>
<li>Click <b>Add</b> and paste your stream's address, then click <b>Test</b> while the stream is
on. The address usually ends in <code>.mp3</code>. If you don't know it, ask whoever looks after
your stream.</li>
<li>Set the time, the time zone and <b>Repeat every week</b>. Choose a time a little before the
part you want, and a maximum length that is sure to cover it.</li>
<li>Turn off <b>Stop after ... min of silence</b> if there can be a long quiet stretch first,
such as microphones being muted during Sunday school.</li>
</ol>

<h3>2. Choose the words</h3>
<p>These are on the <b>After Recording</b> tab.</p>
<ul>
<li><b>Listen for</b> is the word that's always said at the beginning. Leave off the "s":
<code>announcement</code> also finds "announcements", but not the other way around.</li>
<li><b>End at</b> is what's said when that part is over. Listen to two or three past recordings
and look for a phrase that is there every time. A song being given out ("let's open with 366")
ends it too. If neither is heard, you get five minutes of text and a note saying so.</li>
<li>You can put several words or phrases in each box, with commas between them.</li>
</ul>

<h3>3. Set up messages</h3>
<p>Click <b>Message Settings</b> in the main window and fill in one or both.</p>
<h4>Email</h4>{EMAIL_STEPS}
<h4>Telegram</h4>{TELEGRAM_STEPS}
<h4>Tidy up with Claude (optional)</h4>{CLAUDE_STEPS}

<h3>4. Choose who gets them</h3>
<p>Back in <b>Edit</b>, on the <b>After Recording</b> tab, type the email addresses or tick the
Telegram names. <b>Send only to yourself for the first few weeks</b>, and compare the text with
the recording before adding anyone else.</p>
<p>Announcements can include names, illnesses and addresses. Neither email nor Telegram bot
messages are fully private, so be careful who you add, and ask your church first. With
Claude turned on, the text is also sent to Anthropic, the company that makes Claude.</p>

<h3>If something goes wrong</h3>
<ul>
<li>If the stream was down, there was no sound, or the word wasn't heard, a short message says
so instead.</li>
<li>If a message couldn't be sent, the row says why. Fix it, then select the row and click
<b>Send</b>. Anyone who already got it won't get it again.</li>
<li><b>No message at all</b> usually means the computer was off or asleep, or Stream Recorder
wasn't open. The row says if a recording was missed.</li>
<li><b>Wrong part sent?</b> Click <b>Transcript</b> to see what was heard, change the words in
Edit, and the row shows the new result straight away. <b>Send</b> sends it again if you want
that.</li>
</ul>
"""


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Stream Recorder Help")
        self.resize(720, 680)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(_HELP)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        root = QVBoxLayout()
        root.addWidget(browser)
        root.addWidget(buttons)
        self.setLayout(root)
