"""Delete old temporary files and optionally empty the Recycle Bin."""
import ctypes
import os
import tempfile
import time

from core.utils import Command, confirm

REPARSE_POINT = 0x400  # links and junctions: never follow them


def _clean(folder, older_than, dry_run):
    freed = 0
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return 0
    for entry in entries:
        try:
            info = entry.stat(follow_symlinks=False)
            if (entry.is_symlink()
                    or getattr(info, "st_file_attributes", 0) & REPARSE_POINT):
                continue
            if entry.is_dir(follow_symlinks=False):
                freed += _clean(entry.path, older_than, dry_run)
                if not dry_run and info.st_mtime < older_than:
                    os.rmdir(entry.path)  # only succeeds if empty
            elif info.st_mtime < older_than:
                if not dry_run:
                    os.remove(entry.path)
                freed += info.st_size
        except OSError:
            pass  # in use or protected
    return freed


def clean(args):
    folders = {tempfile.gettempdir(),
               os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "Temp")}
    older_than = time.time() - 24 * 3600
    total = sum(_clean(f, older_than, args.dry_run) for f in folders)
    word = "Would free" if args.dry_run else "Freed"
    print(f"{word} {total / 1024 ** 2:.1f} MB from temp folders.")
    if not args.dry_run and confirm("Also empty the Recycle Bin permanently?"):
        ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
        print("Recycle Bin emptied.")


TITLE = "System"

COMMANDS = [Command("clean", "Delete temp files older than one day", clean,
                    lambda p: p.add_argument("--dry-run", action="store_true",
                                             help="only show what would be freed"))]
