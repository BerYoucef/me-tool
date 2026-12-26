"""Save the list of installed programs and reinstall them later."""
import os

from core import winget
from core.utils import Command


def _file(parser):
    parser.add_argument("file", nargs="?", default="apps.json")


def export(args):
    if not winget.available():
        return 1
    path = os.path.abspath(args.file)
    code = winget.call("export", "-o", path, winget.SOURCE_OK)
    if os.path.exists(path):
        print(f"Saved to {path}")
    return code


def import_apps(args):
    if not winget.available():
        return 1
    path = os.path.abspath(args.file)
    if not os.path.isfile(path):
        print(f"File not found: {path}")
        return 1
    return winget.call("import", "-i", path, "--ignore-unavailable", winget.SOURCE_OK)


TITLE = "Programs"

COMMANDS = [
    Command("export", "Save installed programs to a file", export, _file),
    Command("import", "Reinstall programs from that file", import_apps, _file),
]
