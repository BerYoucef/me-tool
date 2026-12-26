"""Network helpers: IP info, DNS flush, saved Wi-Fi passwords of this PC."""
import glob
import os
import tempfile
import xml.etree.ElementTree as ET

from core import utils
from core.utils import Command

NS = {"w": "http://www.microsoft.com/networking/WLAN/profile/v1"}


def wifi():
    # XML export is the same in every Windows language
    with tempfile.TemporaryDirectory() as folder:
        utils.run(["netsh", "wlan", "export", "profile", "key=clear",
                   f"folder={folder}"], capture_output=True)
        files = glob.glob(os.path.join(folder, "*.xml"))
        if not files:
            print("No saved Wi-Fi networks found.")
        for path in files:
            root = ET.parse(path).getroot()
            name = root.findtext("w:name", "?", NS)
            key = root.findtext(".//w:keyMaterial", "(no password)", NS)
            print(f"{name:<32} {key}")


def net(args):
    if args.action == "ip":
        utils.run(["ipconfig"])
    elif args.action == "flush":
        utils.run(["ipconfig", "/flushdns"])
    else:
        wifi()


TITLE = "Network"

COMMANDS = [Command("net", "Network: ip / flush / wifi", net,
                    lambda p: p.add_argument("action", choices=["ip", "flush", "wifi"]),
                    admin=lambda a: a.action == "wifi")]
