"""Turns every script in the "dev" folder into a command of the Dev section.

    dev/my_tool.py            ->  me my-tool
    dev/my_project/main.py    ->  me my-project     (multi-file scripts)

Also .ps1, .bat and .cmd files. Names starting with "_" or "." are ignored.
"""
import ast
import os
import shutil
import sys

from core import ui, utils
from core.utils import Command

TITLE = "Dev"
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev")
RUNNERS = {
    ".py": [sys.executable],
    ".ps1": ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"],
    ".bat": ["cmd", "/c"],
    ".cmd": ["cmd", "/c"],
}


def _describe(path):
    """Return (menu text, needs admin). The script is read, never executed."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as handle:
            source = handle.read()
    except OSError:
        return os.path.basename(path), False
    admin = "# me: admin" in source.splitlines()[:10]
    text = ""
    if path.endswith(".py"):
        try:
            text = ast.get_docstring(ast.parse(source)) or ""
        except SyntaxError:
            pass
    text = text.strip().split("\n")[0] or os.path.basename(path)
    return (text[:50] + "…" if len(text) > 50 else text), admin


def _command(name, path):
    runner = RUNNERS[os.path.splitext(path)[1].lower()]
    text, admin = _describe(path)

    def launch(args):
        return utils.run([*runner, path, *args.extra])

    return Command(name, text, launch, admin=admin, passthrough=True)


def _scan():
    commands = []
    if not os.path.isdir(FOLDER):
        return commands
    for entry in sorted(os.listdir(FOLDER)):
        if entry.startswith(("_", ".")):
            continue
        path = os.path.join(FOLDER, entry)
        stem, ext = os.path.splitext(entry)
        if os.path.isdir(path):
            stem, path = entry, os.path.join(path, "main.py")
            ext = ".py"
        if ext.lower() in RUNNERS and os.path.isfile(path):
            commands.append(_command(stem.lower().replace("_", "-").replace(" ", "-"), path))
    return commands


SHIM = """{!r}
import os
import runpy

runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), {!r}),
               run_name="__main__")
"""


def _overlaps(a, b):
    """True if one folder is inside the other. Works across different drives."""
    a, b = (os.path.join(os.path.normcase(p), "") for p in (a, b))
    return a.startswith(b) or b.startswith(a)


def _add_file(source):
    target = os.path.join(FOLDER, os.path.basename(source))
    if os.path.normcase(source) == os.path.normcase(target):
        return
    if os.path.exists(target) and not utils.confirm(
            f"{os.path.basename(source)} is already in dev. Replace it?"):
        return
    shutil.copy2(source, target)
    print(f"Added {os.path.basename(source)}")


def _add_folder(source):
    """Copy a multi-file script; create main.py if the start file has another name."""
    main = None
    if not os.path.isfile(os.path.join(source, "main.py")):
        scripts = sorted(f for f in os.listdir(source)
                         if os.path.splitext(f)[1].lower() in RUNNERS
                         and not f.startswith(("_", ".")))
        files = [f for f in scripts if f.lower().endswith(".py")]
        if not scripts:
            print("No scripts in that folder.")
            return 1
        print("  0. They are separate scripts: add each one as its own command")
        for number, name in enumerate(files, 1):
            print(f"  {number}. {name}")
        answer = input("Number (0, or the file that starts the program): ").strip()
        if answer == "0":
            for name in scripts:
                _add_file(os.path.join(source, name))
            print("Restart 'me' to see them in the Dev section.")
            return
        if not (answer.isdigit() and 1 <= int(answer) <= len(files)):
            print("Nothing added.")
            return 1
        main = files[int(answer) - 1]
    target = os.path.join(FOLDER, os.path.basename(source))
    if os.path.exists(target):
        if not utils.confirm("Already in dev. Replace it?"):
            return
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(
        "__pycache__", ".git", ".venv", "venv"))
    if main:
        with open(os.path.join(target, "main.py"), "w", encoding="utf-8") as handle:
            text = _describe(os.path.join(target, main))[0]
            handle.write(SHIM.format(text, main))
    print("Added. Restart 'me' to see it in the Dev section.")


def add(args):
    source = os.path.abspath(args.file.strip('"'))
    os.makedirs(FOLDER, exist_ok=True)
    if os.path.isdir(source):
        if _overlaps(source, FOLDER):
            print("That folder is already inside dev, or contains it.")
            return 1
        return _add_folder(source)
    if not os.path.isfile(source) or os.path.splitext(source)[1].lower() not in RUNNERS:
        print("Give a folder, or a .py, .ps1, .bat or .cmd file.")
        return 1
    _add_file(source)
    print("Restart 'me' to see it in the Dev section.")


COMMANDS = [
    Command("add", "Add a script or folder to the Dev section", add,
            lambda p: p.add_argument("file")),
    *_scan(),
]
