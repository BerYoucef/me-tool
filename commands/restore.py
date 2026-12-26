"""Create a System Restore point."""
import os

from core import utils
from core.utils import Command


def restore_point(args):
    # The name goes through an environment variable, so it is never run as code
    env = dict(os.environ, ME_POINT=args.name)
    code = utils.run(
        ["powershell", "-NoProfile", "-Command",
         "$ErrorActionPreference='Stop'; Checkpoint-Computer "
         "-Description $env:ME_POINT -RestorePointType MODIFY_SETTINGS"], env=env)
    if code:
        print("Failed. Make sure System Protection is turned on for drive C:.")
    else:
        print("Finished. Windows creates at most one point per 24 hours by default.")
    return code


TITLE = "System"

COMMANDS = [Command("restore-point", "Create a System Restore point", restore_point,
                    lambda p: p.add_argument("name", nargs="?", default="me toolbox"),
                    admin=True)]
