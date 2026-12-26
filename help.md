# إضافة أقسام وأوامر في me

لا تحتاج أبداً لتعديل `me.py`. أي ملف في `commands/` يُكتشف تلقائياً، وسطر `TITLE` يحدد القسم.

## 1. إضافة سكربت جاهز إلى قسم Dev

انسخ السكربت إلى مجلد `dev/`، أو استعمل:

```
me add "C:\path\script.py"
```

- اسم الأمر هو اسم الملف، و `_` تتحول إلى `-`.
- الوصف في القائمة هو أول سطر من الـ docstring.
- سكربت من عدة ملفات: `dev/اسم_المشروع/main.py`.
- يحتاج صلاحيات المدير: أضف `# me: admin` في أول 10 أسطر.
- الأنواع المقبولة: `.py` و `.ps1` و `.bat` و `.cmd`.

### سكربت من عدة ملفات

```
me add "C:\path\my_project"
```

يسألك عن ملف التشغيل إذا لم يكن اسمه `main.py`.

## 2. قسم جديد تكتب أوامره بنفسك

مثال `commands/media.py`:

```python
from core.utils import Command

TITLE = "Media"


def hello(args):
    print("Media tools")


COMMANDS = [Command("media-hello", "Test command", hello)]
```

## 3. قسم جديد للسكربتات الجاهزة (مثل Dev)

أنشئ مجلد `me/tools/` وضع فيه سكربتاتك، ثم أنشئ `commands/tools.py`:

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

لقسم آخر: انسخ الملف وغيّر اسمه و `TITLE` واسم المجلد.

ملاحظات:

- هذه الطريقة تقرأ ملفات `.py` فقط.
- أمر `me add` يضيف إلى `dev` وحده، فانسخ السكربتات للمجلدات الأخرى يدوياً.

## تغيير الأسماء والأوصاف

```
me rename myscripts hub
me desc hub My scripts manager
me section Dev Projects
me reset hub
```

تُحفظ في `names.json` ولا تتعدل أي ملفات. `reset` يرجع اسم الأمر ووصفه، وليس اسم القسم.

## تنبيهات

- لا تكرر اسم أمر موجود، وإلا يظهر تحذير ويُتجاهل الثاني.
- أعد تشغيل `me` بعد إضافة أي ملف.
- تفاصيل كتابة الأوامر (الخيارات والألوان والدوال المساعدة) في `GUIDE.md`.
