"""List, disable and enable startup programs (same switch Task Manager uses)."""
import os

from core import utils
from core.utils import Command

RUN = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
RUN32 = r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
APPROVED = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"


def _open(hive, path, access=0):
    import winreg
    return winreg.OpenKey(getattr(winreg, hive), path, 0,
                          access or winreg.KEY_READ | winreg.KEY_WOW64_64KEY)


def _enabled(hive, group, name):
    import winreg
    try:
        with _open(hive, rf"{APPROVED}\{group}") as key:
            data = winreg.QueryValueEx(key, name)[0]
        return not data or data[0] % 2 == 0  # odd first byte = disabled
    except FileNotFoundError:
        return True


def entries():
    """Return [(name, hive, group), ...] in a stable order."""
    import winreg
    found = []
    for hive, path, group in (("HKEY_CURRENT_USER", RUN, "Run"),
                              ("HKEY_LOCAL_MACHINE", RUN, "Run"),
                              ("HKEY_LOCAL_MACHINE", RUN32, "Run32")):
        try:
            with _open(hive, path) as key:
                for i in range(winreg.QueryInfoKey(key)[1]):
                    found.append((winreg.EnumValue(key, i)[0], hive, group))
        except FileNotFoundError:
            pass
    tail = r"Microsoft\Windows\Start Menu\Programs\Startup"
    for hive, var in (("HKEY_CURRENT_USER", "APPDATA"),
                      ("HKEY_LOCAL_MACHINE", "ProgramData")):
        folder = os.path.join(os.environ.get(var, ""), tail)
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if name.lower() != "desktop.ini":
                    found.append((name, hive, "StartupFolder"))
    return found


def _set(name, hive, group, enabled):
    import winreg
    data = bytes([2 if enabled else 3]) + bytes(11)
    with winreg.CreateKeyEx(getattr(winreg, hive), rf"{APPROVED}\{group}", 0,
                            winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_BINARY, data)


def startup(args):
    items = entries()
    if args.action == "list":
        print(f"{'#':>3}  {'State':<9}{'Scope':<11}Name")
        for number, (name, hive, group) in enumerate(items, 1):
            state = "enabled" if _enabled(hive, group, name) else "disabled"
            scope = "you" if hive == "HKEY_CURRENT_USER" else "all users"
            print(f"{number:>3}  {state:<9}{scope:<11}{name}")
        return
    if not args.number or not 1 <= args.number <= len(items):
        print("Give a valid number from: me startup list")
        return 1
    name, hive, group = items[args.number - 1]
    _set(name, hive, group, args.action == "enable")
    print(f"{name}: {args.action}d")


def _needs_admin(args):
    if args.action == "list" or not args.number:
        return False
    items = entries()
    return (1 <= args.number <= len(items)
            and items[args.number - 1][1] == "HKEY_LOCAL_MACHINE")


def _args(parser):
    parser.add_argument("action", nargs="?", default="list",
                        choices=["list", "disable", "enable"])
    parser.add_argument("number", nargs="?", type=int)


TITLE = "System"

COMMANDS = [Command("startup", "Startup programs: list/disable/enable",
                    startup, _args, admin=_needs_admin)]
