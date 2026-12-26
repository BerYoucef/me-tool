"""Turns every script in the "dev" folder into a command of the Dev section.

"me add" puts command files (with a COMMANDS list) in "commands" instead.

    dev/my_tool.py            ->  me my-tool
    dev/my_project/main.py    ->  me my-project     (multi-file scripts)

Also .ps1, .bat and .cmd files. Names starting with "_" or "." are ignored.
"""
import ast
import importlib.util
import os
import shutil
import sys

from core import settings, ui, utils
from core.utils import Command

TITLE = "Dev"
FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev")
COMMANDS_FOLDER = os.path.dirname(os.path.abspath(__file__))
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


def _key(filename):
    return filename.lower().replace("_", "-").replace(" ", "-")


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
            commands.append(_command(_key(stem), path))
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
        return [_key(os.path.splitext(os.path.basename(source))[0])]
    if os.path.exists(target) and not utils.confirm(
            f"{os.path.basename(source)} is already in dev. Replace it?"):
        return []
    shutil.copy2(source, target)
    print(f"Added {os.path.basename(source)}")
    return [_key(os.path.splitext(os.path.basename(source))[0])]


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
            return None
        print("  0. They are separate scripts: add each one as its own command")
        for number, name in enumerate(files, 1):
            print(f"  {number}. {name}")
        answer = input("Number (0, or the file that starts the program): ").strip()
        if answer == "0":
            return [key for name in scripts
                    for key in _add_file(os.path.join(source, name))]
        if not (answer.isdigit() and 1 <= int(answer) <= len(files)):
            print("Nothing added.")
            return None
        main = files[int(answer) - 1]
    target = os.path.join(FOLDER, os.path.basename(source))
    if os.path.exists(target):
        if not utils.confirm("Already in dev. Replace it?"):
            return []
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(
        "__pycache__", ".git", ".venv", "venv"))
    if main:
        with open(os.path.join(target, "main.py"), "w", encoding="utf-8") as handle:
            text = _describe(os.path.join(target, main))[0]
            handle.write(SHIM.format(text, main))
    print("Added.")
    return [_key(os.path.basename(source))]


def _ask_category():
    titles = list(settings.categories())
    for number, title in enumerate(titles, 1):
        print(f"  {number}. {title}")
    answer = input("Category (number or new name, Enter = Dev): ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(titles):
        return titles[int(answer) - 1]
    return answer


def _place(keys, category):
    """Save the chosen category for the scripts that were just added."""
    if keys is None:
        return 1
    if not keys:
        return 0
    category = category or _ask_category()
    for key in keys:
        if any(c.key == key and c.section_key != TITLE
               for c in settings.registry.values()):
            ui.warning(f"'{key}' is already a command. Rename the file and add it again.")
        elif category:
            title = settings.set_category(key, category)
            print(f"{key} -> {title}")
    settings.changed = True  # reload the menu, no restart needed
    return 0


def _is_command_file(path):
    """True for a .py file with a top-level COMMANDS list. Read, not executed."""
    if not path.lower().endswith(".py"):
        return False
    try:
        with open(path, encoding="utf-8-sig") as handle:
            tree = ast.parse(handle.read())
    except (OSError, SyntaxError, ValueError):
        return False
    return any(isinstance(target, ast.Name) and target.id == "COMMANDS"
               for node in tree.body if isinstance(node, ast.Assign)
               for target in node.targets)


def _add_command_file(source, category):
    """Put a command file in "commands" and remember its category in names.json."""
    stem = os.path.splitext(os.path.basename(source))[0]
    if not stem.isidentifier() or stem.startswith("_"):
        ui.error("Command file names: English letters, digits and _ only.")
        return 1
    target = os.path.join(COMMANDS_FOLDER, stem + ".py")
    spec = importlib.util.spec_from_file_location("_new_command", source)
    module = importlib.util.module_from_spec(spec)
    try:  # check it loads before touching anything
        spec.loader.exec_module(module)
        names = [command.name for command in module.COMMANDS]
    except Exception as exc:
        ui.error(f"Not added, the file does not load: {exc}")
        return 1
    for cmd in settings.registry.values():
        if (cmd.key in names and cmd.section_key != TITLE
                and cmd.func.__module__ != f"commands.{stem}"):
            ui.error(f"Not added, '{cmd.key}' is already a command.")
            return 1
    if os.path.normcase(source) != os.path.normcase(target):
        if os.path.exists(target) and not utils.confirm(
                f"{stem}.py is already in commands. Replace it?"):
            return 0
        shutil.copy2(source, target)
        # an old copy in "dev" would show the same command twice
        if os.path.normcase(os.path.dirname(source)) == os.path.normcase(FOLDER):
            os.remove(source)
        print(f"Added {stem}.py to commands")
    for name in names:
        if category:
            print(f"{name} -> {settings.set_category(name, category)}")
    settings.changed = True
    return 0


def add(args):
    source = os.path.abspath(args.file.strip('"'))
    category = " ".join(args.category).strip('"')
    os.makedirs(FOLDER, exist_ok=True)
    if os.path.isdir(source):
        if _overlaps(source, FOLDER):
            print("That folder is already inside dev, or contains it.")
            return 1
        return _place(_add_folder(source), category)
    if not os.path.isfile(source) or os.path.splitext(source)[1].lower() not in RUNNERS:
        print("Give a folder, or a .py, .ps1, .bat or .cmd file.")
        return 1
    if _is_command_file(source):
        return _add_command_file(source, category)
    return _place(_add_file(source), category)


def _add_args(parser):
    parser.add_argument("file")
    parser.add_argument("category", nargs="*")


COMMANDS = [
    Command("add", "Add a script: add <file or folder> [category]", add, _add_args),
    *_scan(),
]
