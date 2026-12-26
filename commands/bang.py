"""Add, remove and list the bangs of the web command."""
import re

from commands import web
from core import ui
from core.utils import Command

TITLE = "Web"


def bang(args):
    custom = web.load_custom()  # a broken file stops here, so it is not overwritten

    if args.action == "list":
        ui.section("Bangs")
        for name, url in {**web.BUILTIN, **custom}.items():
            print(f"  {ui.paint(f'--{name:<12}', 'cyan', 'bold')} {url}")
        return 0

    name = (args.name or input("  Shortcut (e.g. yt): ")).strip().lstrip("-").lower()

    if args.action == "remove":
        if name not in custom:
            ui.error(f"--{name} is not one of your bangs (built-in ones stay).")
            return 1
        del custom[name]
        web.save_custom(custom)
        print(f"  Removed --{name}")
        return 0

    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name == "help":
        ui.error("Use letters, numbers and '-' only (not 'help').")
        return 1
    url = (args.url or input("  URL (put %s where the words go): ")).strip().strip('"')
    if not url.startswith(("http://", "https://")) or "%s" not in url:
        ui.error("The URL must start with http(s):// and contain %s")
        return 1
    if name in web.BUILTIN or name in custom:
        ui.warning(f"Replacing --{name}")
    custom[name] = url
    web.save_custom(custom)
    print(f"  Saved. Try: web test --{name}")
    return 0


def _args(parser):
    parser.add_argument("action", choices=["add", "remove", "list"])
    parser.add_argument("name", nargs="?", help="shortcut, e.g. yt")
    parser.add_argument("url", nargs="?", help="URL with %%s instead of the words")


COMMANDS = [Command("bang", "Bangs: add / remove / list", bang, _args)]