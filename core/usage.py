"""Counts how often each command is used (usage.json, stays on this PC)."""
import json
import os

PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "usage.json")


def _load():
    try:
        with open(PATH, encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def record(key):
    data = _load()
    data[key] = data.get(key, 0) + 1
    try:
        with open(PATH, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
    except OSError:
        pass  # counting must never break a command


def top(registry, limit=5):
    """Current names of the most used commands."""
    data = _load()
    used = [(data[c.key], name) for name, c in registry.items() if c.key in data]
    return [name for _, name in sorted(used, key=lambda u: (-u[0], u[1]))[:limit]]
