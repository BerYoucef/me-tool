"""Add the me folder (or any folder) to your user PATH."""
import argparse
import ctypes
import os
import sys


def find_me_folder():
    """Walk up from this script until the folder that holds me.cmd."""
    folder = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isfile(os.path.join(folder, "me.cmd")):
            return folder
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def same(a, b):
    def clean(p):
        return os.path.normcase(os.path.normpath(os.path.expandvars(p.strip('" '))))
    return clean(a) == clean(b)


def read_path(key):
    import winreg
    try:
        return winreg.QueryValueEx(key, "Path")
    except FileNotFoundError:
        return "", winreg.REG_EXPAND_SZ


def notify_windows():
    """Tell running programs that the environment changed."""
    result = ctypes.c_size_t()
    ctypes.windll.user32.SendMessageTimeoutW(
        0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, ctypes.byref(result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", help="default: the me folder")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--remove", action="store_true", help="remove it from PATH")
    group.add_argument("--list", action="store_true", help="show your user PATH")
    args = parser.parse_args()

    if sys.platform != "win32":
        print("This script is for Windows.")
        return 1
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        value, kind = read_path(key)
        parts = [p for p in value.split(";") if p]

        if args.list:
            print("\n".join(parts) or "Your user PATH is empty.")
            return 0

        folder = args.folder.strip('"') if args.folder else find_me_folder()
        if not folder:
            print("me.cmd not found. Give the folder: add-to-path <folder>")
            return 1
        folder = os.path.abspath(folder)
        others = [p for p in parts if not same(p, folder)]
        found = len(others) != len(parts)

        if args.remove:
            if not found:
                print(f"Not in PATH: {folder}")
                return 0
            parts = others
        else:
            if not os.path.isdir(folder):
                print(f"Folder not found: {folder}")
                return 1
            if found:
                print(f"Already in PATH: {folder}")
                return 0
            parts.append(folder)

        winreg.SetValueEx(key, "Path", 0, kind, ";".join(parts))

    notify_windows()
    print(f"{'Removed' if args.remove else 'Added'}: {folder}")
    print("Close this terminal and open a new one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
