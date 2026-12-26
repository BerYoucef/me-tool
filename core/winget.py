"""Thin wrapper around winget, including parsing of its text tables."""
import shutil
import subprocess
import unicodedata

from core import utils

SOURCE_OK = "--accept-source-agreements"


def available():
    if shutil.which("winget"):
        return True
    print("winget was not found. Install 'App Installer' from the Microsoft Store.")
    return False


def _cells(text):
    """Split text into screen cells (wide characters take two)."""
    cells = []
    for char in text:
        cells.append(char)
        if unicodedata.east_asian_width(char) in ("W", "F"):
            cells.append("")
    return cells


def parse_table(output):
    """Turn winget's table into a list of rows: [name, id, version, ...].

    Column positions come from the header line, so it works even when
    Windows is not in English.
    """
    lines = [line.split("\r")[-1].rstrip() for line in output.split("\n")]
    for i, line in enumerate(lines):
        if i and len(line) > 10 and set(line) == {"-"}:
            break
    else:
        return []

    header = _cells(lines[i - 1])
    starts = [p for p, c in enumerate(header)
              if c.strip() and (p == 0 or header[p - 1] == " ")]
    rows = []
    for line in lines[i + 1:]:
        if not line:
            break
        cells = _cells(line)
        # a real row has a space before every column; footer text usually not
        if any(p < len(cells) and cells[p - 1] not in (" ", "") for p in starts[1:]):
            continue
        row = ["".join(cells[a:b]).strip()
               for a, b in zip(starts, starts[1:] + [None])]
        if len(row) > 1 and row[0] and row[1] and " " not in row[1].rstrip("…"):
            rows.append(row)
    return rows


def query(action, term):
    """Run 'winget search|list <term>' and return (rows, raw_output)."""
    result = subprocess.run(
        ["winget", action, term, SOURCE_OK],
        capture_output=True, encoding="utf-8", errors="replace")
    return parse_table(result.stdout), result.stdout


def show_rows(rows):
    print(f"\n{'#':>3}  {'Name':<35} {'ID':<40} Version")
    for number, row in enumerate(rows, 1):
        version = row[2] if len(row) > 2 else ""
        print(f"{number:>3}  {row[0][:35]:<35} {row[1]:<40} {version}")


def choose(rows, verb):
    answer = input(f"\nNumber to {verb} (Enter to cancel): ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(rows):
        return rows[int(answer) - 1]
    print("Nothing changed.")
    return None


def id_args(package_id):
    # winget shortens long IDs with "…"; then match on the visible part only
    if package_id.endswith("…"):
        return ["--id", package_id.rstrip("…")]
    return ["--id", package_id, "--exact"]


def call(*args):
    return utils.run(["winget", *args])
