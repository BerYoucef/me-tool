# Writing a new command file

Put one `.py` file in `commands/`. Never edit `me.py`: it finds the file by itself.

## Template (`commands/example.py`)

```python
"""One line saying what this file does."""
from core import ui, utils
from core.utils import Command

TITLE = "Example"          # menu section (optional, default: file name)


def ping(args):
    """Every command receives the parsed arguments."""
    ui.warning(f"Pinging {args.host}...")
    return utils.run(["ping", "-n", str(args.count), args.host])  # 0 = success


def _args(parser):         # standard argparse
    parser.add_argument("host")
    parser.add_argument("-c", "--count", type=int, default=4)


COMMANDS = [
    Command("ping", "Ping a host", ping, _args),
]
```

Try it: `me ping -h`, then `me ping github.com -c 2`.

## Command fields

| Field | Meaning |
|---|---|
| `name` | what you type; must be unique |
| `help` | one short line for the menu |
| `func` | `func(args)`; return 0 or None on success |
| `add_args` | optional function that adds arguments |
| `admin` | `True`, `False`, or `lambda args: ...` |

## Helpers

| Call | Use |
|---|---|
| `utils.run([...])` | run a program, returns its exit code |
| `utils.confirm("Sure?")` | yes/no question, default no |
| `ui.paint("text", "green", "bold")` | colored text |
| `ui.section("Title")` | section line |
| `ui.warning("..")`, `ui.error("..")` | messages |

Colors: red, green, yellow, blue, magenta, cyan, plus bold and dim.

## Rules

- Pass commands as a list (`["ping", host]`), never `shell=True` with user text.
- Ask with `utils.confirm` before deleting or changing anything important.
- Import Windows-only modules such as `winreg` inside functions.
- A file with an error is skipped with a warning; the other commands keep working.

## Adding your own scripts (no code changes)

Put the script in the `dev/` folder, or run `me add "C:\path\to\script.py"`.
It appears in the **Dev** section, and all arguments go straight to it:

    me setup-android-sdk -y

- Command name: the file name, with `_` turned into `-`.
- Menu text: the first line of the script's docstring.
- Multi-file script: `dev/my_project/main.py` becomes `me my-project`.
- Needs administrator: put the line `# me: admin` in the first 10 lines.
