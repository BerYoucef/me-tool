"""Pause, disable and restore Windows Update.

"disable" also installs a scheduled task (runs as SYSTEM at startup and every
30 minutes) that applies the lock again if Windows undoes it.
"""
import os
from datetime import datetime, timedelta, timezone

from core import utils
from core.utils import Command

UX = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
POLICY = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
PAUSE_STARTS = ["PauseUpdatesStartTime", "PauseFeatureUpdatesStartTime",
                "PauseQualityUpdatesStartTime"]
PAUSE_ENDS = ["PauseUpdatesExpiryTime", "PauseFeatureUpdatesEndTime",
              "PauseQualityUpdatesEndTime"]
# service name -> normal start mode
SERVICES = {"wuauserv": "demand", "UsoSvc": "delayed-auto"}
WU = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
TASK = "me-block-updates"
# (key, name, value): point updates at a server that does not exist
LOCK = [
    (POLICY, "NoAutoUpdate", 1),
    (POLICY, "UseWUServer", 1),
    (WU, "WUServer", "http://127.0.0.1"),
    (WU, "WUStatusServer", "http://127.0.0.1"),
    (WU, "DoNotConnectToWindowsUpdateInternetLocations", 1),
]


def _read(path, name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, name)[0]
    except FileNotFoundError:
        return None


def _write(path, name, value):
    """Set a value, or delete it when value is None."""
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, path, 0,
                            winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
        if value is None:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
        else:
            kind = winreg.REG_DWORD if isinstance(value, int) else winreg.REG_SZ
            winreg.SetValueEx(key, name, 0, kind, value)


def _task_command():
    """One command line stored inside the task itself (only admins can edit it).

    It deliberately does not run a .py file: a script in a user folder that
    runs as SYSTEM would let any program take over the PC.
    """
    parts = []
    for path, name, value in LOCK:
        kind = "REG_DWORD" if isinstance(value, int) else "REG_SZ"
        parts.append(f'reg add HKLM\\{path} /v {name} /t {kind} /d {value} /f')
    for name in SERVICES:
        parts += [f"sc config {name} start= disabled", f"sc stop {name}"]
    # keep Microsoft Defender virus definitions updating anyway
    parts.append(r'"%ProgramFiles%\Windows Defender\MpCmdRun.exe" -SignatureUpdate -MMPC')
    return "/c " + " & ".join(parts)


def _powershell(script, **extra):
    env = dict(os.environ, **extra)
    return utils.run(["powershell", "-NoProfile", "-Command",
                      "$ErrorActionPreference='Stop'; " + script],
                     env=env, capture_output=True)


def _task_exists():
    return utils.run(["schtasks", "/query", "/tn", TASK], capture_output=True) == 0


def status():
    print("Paused until :", _read(UX, "PauseUpdatesExpiryTime") or "not paused")
    locked = all(_read(p, n) == v for p, n, v in LOCK)
    print("Policy lock  :", "on" if locked else "off")
    print("Guard task   :", "installed" if _task_exists() else "not installed")
    modes = {2: "automatic", 3: "manual", 4: "disabled"}
    for name in SERVICES:
        start = _read(rf"SYSTEM\CurrentControlSet\Services\{name}", "Start")
        print(f"Service {name:<9}: {modes.get(start, start)}")


def pause(days):
    days = max(1, min(days, 35))  # Windows allows up to 35 days
    now = datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    for name in PAUSE_STARTS:
        _write(UX, name, now.strftime(fmt))
    for name in PAUSE_ENDS:
        _write(UX, name, (now + timedelta(days=days)).strftime(fmt))
    print(f"Updates paused for {days} days. Check Settings > Windows Update.")


def resume():
    for name in PAUSE_STARTS + PAUSE_ENDS:
        _write(UX, name, None)
    print("Pause removed.")


def disable():
    print("Warning: no more security fixes until you run: me updates enable")
    print("Microsoft Store and some downloads may stop working too.")
    if not utils.confirm("Disable Windows Update permanently?"):
        return
    for path, name, value in LOCK:
        _write(path, name, value)
    for name in SERVICES:
        utils.run(["sc", "stop", name], capture_output=True)
        utils.run(["sc", "config", name, "start=", "disabled"], capture_output=True)
    code = _powershell(
        "$a = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument $env:ME_ARG;"
        "$t = @((New-ScheduledTaskTrigger -AtStartup),"
        "(New-ScheduledTaskTrigger -Once -At (Get-Date) "
        "-RepetitionInterval (New-TimeSpan -Minutes 30)));"
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries "
        "-DontStopIfGoingOnBatteries -StartWhenAvailable;"
        "Register-ScheduledTask -TaskName $env:ME_TASK -Action $a -Trigger $t "
        "-Settings $s -User 'SYSTEM' -RunLevel Highest -Force",
        ME_ARG=_task_command(), ME_TASK=TASK)
    if code:
        print("Could not create the guard task: the lock is NOT permanent.")
    status()
    return code


def enable():
    if _task_exists() and utils.run(["schtasks", "/delete", "/tn", TASK, "/f"],
                                    capture_output=True):
        print("Could not delete the guard task; nothing else was changed.")
        return 1
    for path, name, _ in LOCK:
        _write(path, name, None)
    for name, mode in SERVICES.items():
        if utils.run(["sc", "config", name, "start=", mode], capture_output=True):
            print(f"Could not restore service {name}.")
    utils.run(["sc", "start", "UsoSvc"], capture_output=True)
    resume()
    print("Windows Update is back to normal. Restart the PC.")


def handle(args):
    if args.action == "pause":
        pause(args.days)
    else:
        return {"status": status, "resume": resume,
                "disable": disable, "enable": enable}[args.action]()


def _args(parser):
    parser.add_argument("action", nargs="?", default="status",
                        choices=["status", "pause", "resume", "disable", "enable"])
    parser.add_argument("days", nargs="?", type=int, default=7,
                        help="days to pause (1-35)")


TITLE = "Windows Update"

COMMANDS = [Command("updates", "Windows Update: status/pause/resume/disable/enable",
                    handle, _args, admin=True)]
