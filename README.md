# me

[العربية](#العربية) | [English](#english)

---

## العربية

- [التشغيل](#التشغيل) · [الأوامر](#الأوامر) · [إضافة السكربتات](#إضافة-سكربتاتك) · [التخصيص](#التخصيص) · [كتابة أمر جديد](#كتابة-أمر-جديد)

أداة يومية لويندوز 10 و 11. تحتاج Python 3.8 أو أحدث و winget، بدون أي مكتبات من `pip`.

### التشغيل

```
.\me                 القائمة التفاعلية
.\me search vlc      تشغيل أمر مباشرة
.\me dev             عرض أدوات قسم
.\me help            عرض كل الأوامر
```

لاستعمال `me` من أي مكان أضف مجلده إلى `PATH` ثم افتح طرفية جديدة.

في الشاشة الرئيسية: **رقم** يفتح القسم، و**حرف** (a-e) يشغل أحد أكثر أوامرك استعمالاً، و `all` يعرض الكل، و `cls` يرجع للرئيسية، و `exit` للخروج.

### الأوامر

```
search / install / remove / show <name>
list    update    outdated    upgrade [name]
export [file]     import [file]
clean [--dry-run]     restore-point [name]
startup [list | disable N | enable N]
info    battery
net ip | flush | wifi
shutdown N    restart N    cancel
updates [status | pause DAYS | resume | disable | enable]
add <file or folder> [category]
rename <old> <new>    desc <command> <text>
reset <command>       section <old> <new>
```

الأوامر التي تحتاج صلاحيات المدير تفتح نافذة جديدة وتطلبها.

**تعطيل التحديثات:** `updates disable` يوقف الخدمات ويضيف مهمة تعيد القفل كل 30 دقيقة، و `updates enable` يرجع كل شيء. ليس مضموناً 100%، ويبقى الجهاز بدون إصلاحات أمنية وقد يتوقف متجر مايكروسوفت، لذلك فعّل التحديثات وحدّث من وقت لآخر.

### إضافة سكربتاتك

```
me add "C:\path\script.py"
me add "C:\path\my_project" Games
.\me move gitme Projects
```

أو انسخها يدوياً إلى `dev/`، ثم أعد تشغيل `me`.

- الأنواع: `.py` و `.ps1` و `.bat` و `.cmd`.
- اسم الأمر هو اسم الملف أو المجلد بأحرف صغيرة، و `_` تصير `-`.
- الوصف هو أول سطر من الـ docstring.
- كل ما تكتبه بعد الاسم يذهب إلى السكربت نفسه.
- يحتاج صلاحيات المدير: أضف `# me: admin` في أول 10 أسطر.
- المجلد: يبحث عن `main.py`، وإن لم يوجد تختار ملف التشغيل، أو **0** لإضافة كل سكربت لوحده (بدون المجلدات الفرعية وملفات البيانات).
- اقرأ ملفات مشروعك نسبة إلى `Path(__file__).parent`.
- المضاف نسخة، فأعد `add` بعد تعديل الأصل.

### التخصيص

```
me rename myscripts hub
me desc hub My scripts manager
me section Dev Projects
me reset hub
```

تُحفظ في `names.json`. أمر `reset` لا يرجع اسم القسم. عداد الاستعمال في `usage.json`.

### كتابة أمر جديد

ضع ملف `.py` في `commands/` ولا تعدل `me.py`. سطر `TITLE` يحدد القسم. مثال `commands/example.py`:

```python
"""One line saying what this file does."""
from core import ui, utils
from core.utils import Command

TITLE = "Example"


def ping(args):
    ui.warning(f"Pinging {args.host}...")
    return utils.run(["ping", "-n", str(args.count), args.host])


def _args(parser):
    parser.add_argument("host")
    parser.add_argument("-c", "--count", type=int, default=4)


COMMANDS = [Command("ping", "Ping a host", ping, _args)]
```

| الحقل | المعنى |
|---|---|
| `name` | اسم الأمر، بدون تكرار |
| `help` | وصف قصير |
| `func` | الدالة `func(args)`، ترجع 0 أو None عند النجاح |
| `add_args` | خيارات الأمر (اختياري) |
| `admin` | `True` أو `False` أو `lambda args: ...` |

دوال مساعدة: `utils.run`، `utils.confirm`، `ui.paint`، `ui.section`، `ui.warning`، `ui.error`.

قواعد: مرر الأوامر كقائمة بدون `shell=True`، واسأل قبل الحذف أو التغيير المهم، واستورد `winreg` داخل الدوال.

### قسم سكربتات جديد

أنشئ مجلد `tools/` ثم ملف `commands/tools.py`:

```python
import os
from commands import scripts

TITLE = "Tools"
FOLDER = os.path.join(os.path.dirname(scripts.FOLDER), "tools")

COMMANDS = [
    scripts._command(name[:-3].replace("_", "-"), os.path.join(FOLDER, name))
    for name in sorted(os.listdir(FOLDER))
    if name.endswith(".py") and not name.startswith("_")
] if os.path.isdir(FOLDER) else []
```

هذه الطريقة لملفات `.py` فقط، و `me add` ينسخ إلى `dev` مع إمكانية اختيار قسم العرض.

### الملفات

| المسار | الوظيفة |
|---|---|
| `me.py` | الملف الرئيسي والشاشات |
| `core/` | الألوان والشعار والدوال المشتركة |
| `commands/` | ملف لكل وظيفة |
| `dev/` | سكربتاتك |

---

## English

- [Running](#running) · [Commands](#commands) · [Your scripts](#adding-your-scripts) · [Customizing](#customizing) · [New command](#writing-a-new-command)

A daily-use toolbox for Windows 10/11. Needs Python 3.8+ and winget. No pip packages.

### Running

```
.\me                 interactive menu
.\me search vlc      run a command directly
.\me dev             show one category
.\me help            list every command
```

To use `me` from anywhere, add its folder to your `PATH` and open a new terminal.

On the home screen: a **number** opens a category, a **letter** (a-e) runs one of your most used commands, `all` lists everything, `cls` goes home, `exit` quits.

### Commands

```
search / install / remove / show <name>
list    update    outdated    upgrade [name]
export [file]     import [file]
clean [--dry-run]     restore-point [name]
startup [list | disable N | enable N]
info    battery
net ip | flush | wifi
shutdown N    restart N    cancel
updates [status | pause DAYS | resume | disable | enable]
add <file or folder> [category]
rename <old> <new>    desc <command> <text>
reset <command>       section <old> <new>
```

Commands that need administrator rights open a new window and ask for them.

**Disabling updates:** `updates disable` stops the services and adds a task that re-applies the lock every 30 minutes; `updates enable` undoes it. It is not 100% guaranteed, the PC gets no security fixes and Microsoft Store may stop working, so enable and update from time to time.

### Adding your scripts

```
me add "C:\path\script.py"
me add "C:\path\my_project" Games
.\me move gitme Projects
```

Or copy them into `dev/` yourself, then restart `me`.

- Types: `.py`, `.ps1`, `.bat`, `.cmd`.
- The command name is the file or folder name in lowercase, with `_` turned into `-`.
- The menu text is the first line of the docstring.
- Everything after the name goes to the script itself.
- Needs administrator: put `# me: admin` in the first 10 lines.
- Folders: `main.py` is used; without it you pick the start file, or **0** to add each script separately (subfolders and data files are skipped).
- Read your project files relative to `Path(__file__).parent`.
- Added scripts are copies: run `add` again after editing the original.

### Customizing

```
me rename myscripts hub
me desc hub My scripts manager
me section Dev Projects
me reset hub
```

Saved in `names.json`. `reset` does not restore section names. Usage counts are in `usage.json`.

### Writing a new command

Put a `.py` file in `commands/`; never edit `me.py`. `TITLE` sets the category. Example `commands/example.py`:

```python
"""One line saying what this file does."""
from core import ui, utils
from core.utils import Command

TITLE = "Example"


def ping(args):
    ui.warning(f"Pinging {args.host}...")
    return utils.run(["ping", "-n", str(args.count), args.host])


def _args(parser):
    parser.add_argument("host")
    parser.add_argument("-c", "--count", type=int, default=4)


COMMANDS = [Command("ping", "Ping a host", ping, _args)]
```

| Field | Meaning |
|---|---|
| `name` | what you type; must be unique |
| `help` | one short line |
| `func` | `func(args)`; return 0 or None on success |
| `add_args` | optional function adding arguments |
| `admin` | `True`, `False` or `lambda args: ...` |

Helpers: `utils.run`, `utils.confirm`, `ui.paint`, `ui.section`, `ui.warning`, `ui.error`.

Rules: pass commands as a list, never `shell=True`; ask before deleting or changing anything important; import `winreg` inside functions.

### A new script category

Create a `tools/` folder, then `commands/tools.py`:

```python
import os
from commands import scripts

TITLE = "Tools"
FOLDER = os.path.join(os.path.dirname(scripts.FOLDER), "tools")

COMMANDS = [
    scripts._command(name[:-3].replace("_", "-"), os.path.join(FOLDER, name))
    for name in sorted(os.listdir(FOLDER))
    if name.endswith(".py") and not name.startswith("_")
] if os.path.isdir(FOLDER) else []
```

This reads `.py` files only, and `me add` copies into `dev` (the menu category can be any name).

### Layout

| Path | Purpose |
|---|---|
| `me.py` | main file and screens |
| `core/` | colors, logo, shared helpers |
| `commands/` | one file per feature |
| `dev/` | your scripts |
