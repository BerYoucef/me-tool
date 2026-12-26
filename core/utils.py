"""Helpers shared by all command files."""
import ctypes
import os
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional, Union

PAUSE_FLAG = "--pause-at-end"


@dataclass
class Command:
    name: str
    help: str
    func: Callable
    add_args: Optional[Callable] = None
    admin: Union[bool, Callable] = False  # True, False, or f(args) -> bool
    passthrough: bool = False  # give all arguments to func as args.extra
    key: str = ""          # original name, set by me.py
    section: str = ""      # title shown in the menu
    section_key: str = ""  # original title
    group: str = ""         # category it is shown in (section_key unless moved)


def setup_console():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except AttributeError:
            pass


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except AttributeError:
        return False


def relaunch_as_admin(argv):
    script = os.path.abspath(sys.argv[0])
    params = subprocess.list2cmdline([script, *argv, PAUSE_FLAG])
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", sys.executable, params, os.getcwd(), 1)
    if result <= 32:
        print("Elevation was cancelled or failed.")
        return 1
    return 0


def run(cmd, **kwargs):
    """Run a program, showing its output. Returns the exit code."""
    try:
        return subprocess.run(cmd, **kwargs).returncode
    except FileNotFoundError:
        print(f"Program not found: {cmd[0]}")
        return 1


def confirm(question):
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
