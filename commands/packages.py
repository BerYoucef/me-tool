"""apt-like package commands built on winget."""
from core import winget
from core.utils import Command


def _term(parser):
    parser.add_argument("name", nargs="+", help="program name or ID")


def _search(term):
    rows, raw = winget.query("search", term)
    if rows:
        winget.show_rows(rows)
    else:
        print(raw.strip() or "No results.")
    return rows


def search(args):
    if not winget.available():
        return 1
    rows = _search(" ".join(args.name))
    row = rows and winget.choose(rows, "install")
    if row:
        return winget.call("install", *winget.id_args(row[1]))


def install(args):
    if not winget.available():
        return 1
    term = " ".join(args.name)
    rows, raw = winget.query("search", term)
    exact = [r for r in rows if r[1].lower() == term.lower()]
    if exact:
        row = exact[0]
    elif rows:
        winget.show_rows(rows)
        row = winget.choose(rows, "install")
    else:
        print(raw.strip() or "No results.")
        return 1
    if row:
        return winget.call("install", *winget.id_args(row[1]))


def remove(args):
    if not winget.available():
        return 1
    rows, raw = winget.query("list", " ".join(args.name))
    if not rows:
        print(raw.strip() or "Not installed.")
        return 1
    winget.show_rows(rows)
    row = winget.choose(rows, "remove")
    if row:
        return winget.call("uninstall", *winget.id_args(row[1]))


def show(args):
    if winget.available():
        return winget.call("show", " ".join(args.name))
    return 1


def list_installed(args):
    if winget.available():
        return winget.call("list", *args.name)
    return 1


def update(args):
    if winget.available():
        return winget.call("source", "update")
    return 1


def outdated(args):
    if winget.available():
        return winget.call("upgrade")
    return 1


def upgrade(args):
    if not winget.available():
        return 1
    if args.name:
        return winget.call("upgrade", " ".join(args.name))
    return winget.call("upgrade", "--all")


TITLE = "Programs"

COMMANDS = [
    Command("search", "Search for a program, then pick one to install", search, _term),
    Command("install", "Install a program", install, _term),
    Command("remove", "Uninstall a program", remove, _term),
    Command("show", "Show program details", show, _term),
    Command("list", "List installed programs", list_installed,
            lambda p: p.add_argument("name", nargs="*")),
    Command("update", "Refresh winget sources", update),
    Command("outdated", "List programs with available upgrades", outdated),
    Command("upgrade", "Upgrade all programs, or one", upgrade,
            lambda p: p.add_argument("name", nargs="*")),
]
