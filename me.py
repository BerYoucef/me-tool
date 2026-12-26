"""me - a small daily-use toolbox for Windows 10/11.

Every file in the "commands" folder is loaded automatically. To add a feature,
drop a new .py file there that defines a COMMANDS list (see README.md).
"""
import argparse
import dataclasses
import difflib
import importlib
import os
import pkgutil
import shlex
import sys

import commands
from core import settings, ui, usage, utils


def load_commands():
    found = {}
    groups = {}  # group title -> command names
    custom = settings.load()
    for info in pkgutil.iter_modules(commands.__path__):
        try:
            module = importlib.import_module(f"commands.{info.name}")
        except Exception as exc:  # one broken file must not break the tool
            ui.warning(f"could not load {info.name}: {exc}")
            continue
        section_key = getattr(module, "TITLE", info.name.title())
        for original in getattr(module, "COMMANDS", []):
            mine = custom["commands"].get(original.name, {})
            group = mine.get("section", section_key)  # set by add / move
            title = custom["sections"].get(group, group)
            cmd = dataclasses.replace(
                original, key=original.name, section=title, section_key=section_key,
                group=group,
                name=mine.get("name", original.name),
                help=mine.get("help", original.help))
            if cmd.name in found:
                ui.warning(f"duplicate command '{cmd.name}' in {info.name}")
                continue
            found[cmd.name] = cmd
            groups.setdefault(title, []).append(cmd.name)
    # keep the menu order: group by group
    ordered = {n: found[n] for names in groups.values() for n in names}
    settings.registry = ordered
    return ordered, groups


def build_parser(cmd):
    parser = argparse.ArgumentParser(prog=f"me {cmd.name}", description=cmd.help)
    if cmd.add_args:
        cmd.add_args(parser)
    return parser


def print_help(registry, groups):
    for title, names in groups.items():
        ui.section(title)
        for name in names:
            ui.item("·", name, registry[name].help)
    print(ui.paint("\n  me <command> -h  shows details for a command", "dim"))


def run(registry, argv):
    name, rest = argv[0], argv[1:]
    cmd = registry.get(name)
    if not cmd:
        ui.error(f"Unknown command: {name}")
        word = name.lower()
        close = [n for n, c in registry.items() if word in n or word in c.help.lower()]
        close = close[:5] or difflib.get_close_matches(word, registry, 3)
        if close:
            print(f"    Did you mean: {ui.paint(', '.join(close), 'cyan')} ?")
        return 1
    if cmd.passthrough:  # scripts parse their own arguments, including -h
        args = argparse.Namespace(extra=rest)
    else:
        try:
            args = build_parser(cmd).parse_args(rest)
        except SystemExit as exc:  # -h or bad arguments
            return exc.code or 0

    needs_admin = cmd.admin(args) if callable(cmd.admin) else cmd.admin
    if needs_admin and not utils.is_admin():
        ui.warning("Administrator rights needed. Opening a new window...")
        return utils.relaunch_as_admin(argv)

    if cmd.section_key != "Customize":
        usage.record(cmd.key)
    try:
        return cmd.func(args) or 0
    except KeyboardInterrupt:
        ui.warning("Cancelled.")
    except Exception as exc:
        ui.error(str(exc))
    return 1


def show_home(registry, groups):
    """Frequent commands (letters) and categories (numbers) only."""
    frequent = usage.top(registry)
    if frequent:
        ui.section("Frequent")
        for letter, name in zip("abcde", frequent):
            ui.item(letter, name, registry[name].help)
    ui.section("Categories")
    for number, (title, names) in enumerate(groups.items(), 1):
        preview = ", ".join(names[:4]) + (", …" if len(names) > 4 else "")
        ui.item(number, title, ui.paint(preview, "dim"))
    print(ui.paint("\n  number: open category   letter: run   or type any command\n"
                   "  'all' everything   'cls' home   'exit' quit", "dim"))


def show_category(registry, title, names):
    ui.section(title)
    for number, name in enumerate(names, 1):
        ui.item(number, name, registry[name].help)
    print(ui.paint("\n  number: run   Enter: back to home", "dim"))


def find_category(groups, word):
    return next((t for t in groups if t.lower() == word.lower()), None)


def ask_arguments(cmd):
    """Show how the command is used, then ask. No question if it takes nothing."""
    if cmd.passthrough:
        print(ui.paint("  Options for the script ( -h shows them )", "dim"))
    elif cmd.add_args:
        usage_line = build_parser(cmd).format_usage().replace("usage: me ", "").strip()
        print(ui.paint(f"  Usage: {usage_line}", "dim"))
    else:
        return []
    extra = input(f"  {cmd.name} › ")
    return [p.strip('"') for p in shlex.split(extra, posix=False)]


def interactive(registry, groups):
    def home():
        os.system("cls" if os.name == "nt" else "clear")
        ui.banner(utils.is_admin())
        show_home(registry, groups)

    ui.banner(utils.is_admin())
    show_home(registry, groups)
    current = None  # open category
    while True:
        try:
            line = input(ui.prompt()).strip()
            word = line.lower()
            if word in ("exit", "quit"):
                print(ui.paint("  Bye!", "magenta"))
                return 0
            if word in ("", "cls", "clear", "b", "back", "home"):
                current = None
                home()
                continue
            if word in ("all", "help"):
                current = None
                print_help(registry, groups)
                continue
            # posix=False keeps Windows backslashes intact
            argv = [part.strip('"') for part in shlex.split(line, posix=False)]
            first = argv[0]

            title = find_category(groups, line.strip('"'))
            if current is None and first.isdigit() and 1 <= int(first) <= len(groups):
                title = list(groups)[int(first) - 1]
            if title and first.lower() not in registry:
                current = title
                show_category(registry, title, groups[title])
                continue

            picked = None
            if current and first.isdigit() and 1 <= int(first) <= len(groups[current]):
                picked = groups[current][int(first) - 1]
            elif current is None and len(first) == 1 and first in "abcde":
                frequent = usage.top(registry)
                index = "abcde".index(first)
                picked = frequent[index] if index < len(frequent) else None
            if picked:
                argv[0] = picked
                if len(argv) == 1:
                    argv += ask_arguments(registry[picked])

            run(registry, argv)
            if settings.changed:  # show new names at once
                settings.changed = False
                registry, groups = load_commands()
                current = None
        except (KeyboardInterrupt, EOFError):
            print()
            return 0
        except ValueError as exc:
            ui.error(str(exc))


def main():
    if sys.platform != "win32":
        print("[warning] 'me' is made for Windows.")
    utils.setup_console()
    ui.setup()
    argv = sys.argv[1:]
    pause = utils.PAUSE_FLAG in argv
    argv = [a for a in argv if a != utils.PAUSE_FLAG]
    registry, groups = load_commands()

    if not argv:
        code = interactive(registry, groups)
    elif argv[0] not in registry and find_category(groups, " ".join(argv)):
        title = find_category(groups, " ".join(argv))
        ui.section(title)
        for name in groups[title]:
            ui.item("·", name, registry[name].help)
        code = 0
    elif argv[0] in ("help", "-h", "--help"):
        print_help(registry, groups)
        code = 0
    else:
        code = run(registry, argv)

    if pause:
        input("\nPress Enter to close...")
    return code


if __name__ == "__main__":
    sys.exit(main())
