"""Your own names and descriptions, saved in names.json next to me.py."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "names.json")
registry = {}     # current name -> Command (filled by me.py)
changed = False   # tells the interactive menu to reload


def load():
    data = {"commands": {}, "sections": {}}
    try:
        with open(PATH, encoding="utf-8") as handle:
            data.update(json.load(handle))
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as exc:
        print(f"[warning] names.json ignored: {exc}")
    return data


def save(data):
    global changed
    with open(PATH, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    changed = True
