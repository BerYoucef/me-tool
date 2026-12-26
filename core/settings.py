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


def categories():
    """Shown title -> saved key, for every category in the menu."""
    return {cmd.section: cmd.group for cmd in registry.values()}


def set_category(key, name):
    """Put a command in a category (existing or new). Returns the shown title."""
    name = " ".join(name.split())
    if len(name) < 2 or name.isdigit() or name.lower() in (
            "all", "help", "exit", "quit", "cls", "clear", "back", "home"):
        raise ValueError(f"'{name}' can't be used as a category name.")
    title, group = next(((t, g) for t, g in categories().items()
                         if t.lower() == name.lower()), (name, name))
    data = load()
    data["commands"].setdefault(key, {})["section"] = group
    save(data)
    return title


def save(data):
    global changed
    with open(PATH, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    changed = True
