"""Rename commands and sections, and change descriptions. No files are edited."""
import re

from core import settings, ui
from core.utils import Command

TITLE = "Customize"
RESERVED = {"help", "exit", "quit", "cls", "clear"}


def _find(name):
    cmd = settings.registry.get(name)
    if not cmd:
        ui.error(f"Unknown command: {name}")
    return cmd


def rename(args):
    cmd, new = _find(args.command), args.new.lower()
    if not cmd:
        return 1
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", new) or new in RESERVED:
        ui.error("Use English letters, digits, - or _ (start with a letter).")
        return 1
    if new in settings.registry:
        ui.error(f"'{new}' is already used.")
        return 1
    data = settings.load()
    data["commands"].setdefault(cmd.key, {})["name"] = new
    settings.save(data)
    print(f"{args.command} -> {new}")


def desc(args):
    cmd = _find(args.command)
    if not cmd:
        return 1
    data = settings.load()
    data["commands"].setdefault(cmd.key, {})["help"] = " ".join(args.text)
    settings.save(data)
    print("Description saved.")


def reset(args):
    cmd = _find(args.command)
    if not cmd:
        return 1
    data = settings.load()
    data["commands"].pop(cmd.key, None)
    settings.save(data)
    print("Back to the original name and description.")


def section(args):
    data = settings.load()
    titles = {cmd.section.lower(): cmd.section_key for cmd in settings.registry.values()}
    key = titles.get(args.old.lower())
    if not key:
        ui.error(f"No section called '{args.old}'.")
        return 1
    data["sections"][key] = args.new
    settings.save(data)
    print(f"Section {args.old} -> {args.new}")


def _one(parser):
    parser.add_argument("command")


def _rename_args(parser):
    _one(parser)
    parser.add_argument("new")


def _desc_args(parser):
    _one(parser)
    parser.add_argument("text", nargs="+")


def _section_args(parser):
    parser.add_argument("old")
    parser.add_argument("new")


COMMANDS = [
    Command("rename", "Rename a command: rename <old> <new>", rename, _rename_args),
    Command("desc", "Change a description: desc <command> <text>", desc, _desc_args),
    Command("reset", "Restore a command's original name and text", reset, _one),
    Command("section", "Rename a section: section <old> <new>", section, _section_args),
]
