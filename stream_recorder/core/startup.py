"""Open Stream Recorder when the user signs in to Windows."""

import os
import subprocess
import sys

_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_VALUE = "StreamRecorder"


def is_enabled() -> bool:
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
            return winreg.QueryValueEx(key, _VALUE)[0] == _command()
    except OSError:
        return False


def set_enabled(enabled: bool) -> None:
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, _VALUE, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, _VALUE)
            except FileNotFoundError:
                pass


def _command() -> str:
    if getattr(sys, "frozen", False):
        return subprocess.list2cmdline([sys.executable])
    # pythonw runs without a console window.
    python = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return subprocess.list2cmdline([python, os.path.abspath(sys.argv[0])])
