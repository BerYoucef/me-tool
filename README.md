# me

Daily-use toolbox for Windows 10/11. Needs Python 3.8+ and winget. No pip packages.

    me                  interactive menu
    me search vlc       search, then pick a number to install
    me updates pause 14
    me help

To use `me` from any folder, add this folder to your user PATH
(Start > "Edit environment variables for your account" > Path > New),
then open a new terminal. Without that, run `python me.py` here.

## Adding a command

Create `commands/hello.py`:

```python
from core.utils import Command

def hello(args):
    print("Hello", args.name)

COMMANDS = [Command("hello", "Say hello", hello,
                    lambda p: p.add_argument("name"))]
```

It appears automatically. Use `admin=True` if it needs administrator rights.
