"""Search the web in Firefox, with bangs like --claude or --aimode."""
import json
import os
import shutil
import subprocess
import webbrowser
from urllib.parse import quote_plus

from core import ui
from core.utils import Command

TITLE = "Web"
DEFAULT = "google"
FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bangs.json")
BUILTIN = {
    "google":  "https://www.google.com/search?q=%s",
    "ddg":     "https://duckduckgo.com/?q=%s",
    "aimode":  "https://www.google.com/search?udm=50&q=%s",
    "chatgpt": "https://chatgpt.com/?q=%s",
    "claude":  "https://claude.ai/new?q=%s",
}


def load_custom():
    try:
        with open(FILE, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}


def save_custom(bangs):
    with open(FILE, "w", encoding="utf-8") as handle:
        json.dump(bangs, handle, indent=2, ensure_ascii=False)


def load_bangs():
    try:
        return {**BUILTIN, **load_custom()}
    except (OSError, ValueError) as exc:
        ui.warning(f"Could not read bangs.json: {exc}")
        return dict(BUILTIN)


def find_firefox():
    path = shutil.which("firefox")
    if path:
        return path
    import winreg
    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\firefox.exe"
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            path = winreg.QueryValue(root, key).strip('"')
        except OSError:
            continue
        if os.path.isfile(path):
            return path
    return None


def web(args):
    query = " ".join(args.query).strip()
    if not query:
        ui.error("Write something to search for.")
        return 1
    bangs = load_bangs()
    names = dict.fromkeys(args.bangs or [DEFAULT])  # no duplicates, same order
    urls = [bangs[name].replace("%s", quote_plus(query)) for name in names]
    firefox = find_firefox()
    if firefox:
        command = [firefox]
        for url in urls:
            command += ["-new-tab", url]
        subprocess.Popen(command)
    else:
        ui.warning("Firefox not found. Using the default browser.")
        for url in urls:
            webbrowser.open(url)
    return 0


def _args(parser):
    parser.add_argument("query", nargs="+", help="what to search for")
    for name in load_bangs():
        parser.add_argument(f"--{name}", dest="bangs", action="append_const", const=name)


COMMANDS = [Command("web", "Search the web in Firefox", web, _args)]