"""Scheduled shutdown and restart."""
from datetime import datetime, timedelta

from core import utils
from core.utils import Command


def _schedule(flag, minutes):
    if not 0 < minutes <= 7 * 24 * 60:
        print("Minutes must be between 1 and 10080 (7 days).")
        return 1
    code = utils.run(["shutdown", flag, "/t", str(minutes * 60)])
    if code == 0:
        when = datetime.now() + timedelta(minutes=minutes)
        print(f"Scheduled for {when:%H:%M}. Open programs will be forced to close,")
        print("so save your work. Cancel with: me cancel")
    return code


def shutdown(args):
    return _schedule("/s", args.minutes)


def restart(args):
    return _schedule("/r", args.minutes)


def cancel(args):
    return utils.run(["shutdown", "/a"])


def _minutes(parser):
    parser.add_argument("minutes", type=int)


TITLE = "Power"

COMMANDS = [
    Command("shutdown", "Shut down after N minutes", shutdown, _minutes),
    Command("restart", "Restart after N minutes", restart, _minutes),
    Command("cancel", "Cancel a scheduled shutdown/restart", cancel),
]
