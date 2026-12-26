"""System information and battery health report."""
import os

from core import utils
from core.utils import Command

SCRIPT = r"""
$os  = Get-CimInstance Win32_OperatingSystem
$pc  = Get-CimInstance Win32_ComputerSystem
$up  = (Get-Date) - $os.LastBootUpTime
"Computer : {0} {1}" -f $pc.Manufacturer, $pc.Model
"Windows  : {0} (build {1})" -f $os.Caption, $os.BuildNumber
"CPU      : " + ((Get-CimInstance Win32_Processor).Name -join ', ')
"GPU      : " + ((Get-CimInstance Win32_VideoController).Name -join ', ')
"RAM      : {0:N1} GB total, {1:N1} GB free" -f ($pc.TotalPhysicalMemory/1GB), ($os.FreePhysicalMemory/1MB)
Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
  "Disk {0}  : {1:N1} GB free of {2:N1} GB" -f $_.DeviceID, ($_.FreeSpace/1GB), ($_.Size/1GB) }
"Uptime   : {0} days {1} hours {2} minutes" -f $up.Days, $up.Hours, $up.Minutes
"""


def info(args):
    return utils.run(["powershell", "-NoProfile", "-Command", SCRIPT])


def battery(args):
    path = os.path.join(os.path.expanduser("~"), "battery-report.html")
    code = utils.run(["powercfg", "/batteryreport", "/output", path])
    if code:
        print("No report. This PC may not have a battery.")
    else:
        os.startfile(path)
    return code


TITLE = "System"

COMMANDS = [
    Command("info", "Show system information", info),
    Command("battery", "Create and open the battery health report", battery),
]
