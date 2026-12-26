"""Colors and drawing helpers (standard library only)."""
import ctypes
import os
import shutil
import sys

CODES = {"bold": "1", "dim": "2", "red": "91", "green": "92", "yellow": "93",
         "blue": "94", "magenta": "95", "cyan": "96"}
enabled = False

LOGO = [
    "███╗   ███╗ ███████╗",
    "████╗ ████║ ██╔════╝",
    "██╔████╔██║ █████╗  ",
    "██║╚██╔╝██║ ██╔══╝  ",
    "██║ ╚═╝ ██║ ███████╗",
    "╚═╝     ╚═╝ ╚══════╝",
]


def setup():
    """Turn colors on when the output is a terminal that supports them."""
    global enabled
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return
    if sys.platform == "win32":
        kernel = ctypes.windll.kernel32
        kernel.GetStdHandle.restype = ctypes.c_void_p
        kernel.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        kernel.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        handle = kernel.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            return
        if not kernel.SetConsoleMode(handle, mode.value | 4):  # ANSI support
            return
        kernel.SetConsoleTitleW("me - Windows toolbox")
    enabled = True


def paint(text, *styles):
    if not enabled:
        return text
    return f"\033[{';'.join(CODES[s] for s in styles)}m{text}\033[0m"


def width():
    return max(40, min(shutil.get_terminal_size((80, 24)).columns - 2, 76))


def banner(admin):
    print()
    for line, color in zip(LOGO, ["cyan", "cyan", "blue", "blue", "magenta", "magenta"]):
        print("  " + paint(line, color, "bold"))
    badge = paint("● admin", "green") if admin else paint("○ standard user", "yellow")
    print(f"\n  {paint('Your daily Windows toolbox', 'bold')}   {badge}")


def section(title):
    line = "─" * max(2, width() - len(title) - 5)
    print(f"\n  {paint('──', 'dim')} {paint(title, 'magenta', 'bold')} {paint(line, 'dim')}")


def item(number, name, text):
    print(f"  {paint(f'{number:>3}', 'yellow')}  "
          f"{paint(f'{name:<18}', 'cyan', 'bold')} {text}")


def error(text):
    print(paint(f"  ✖ {text}", "red"))


def warning(text):
    print(paint(f"  ▲ {text}", "yellow"))


def prompt():
    # \001 \002 are not needed on the Windows console
    return f"\n{paint('me', 'cyan', 'bold')} {paint('❯', 'magenta', 'bold')} "
