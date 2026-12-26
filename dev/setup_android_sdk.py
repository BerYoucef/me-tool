#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install the Android build tools from the terminal, without Android Studio.

Default Windows layout:
    D:\\Dev\\Android\\jdk
    D:\\Dev\\Android\\Sdk\\cmdline-tools\\latest
    D:\\Dev\\Android\\Sdk\\platform-tools
    D:\\Dev\\Android\\Sdk\\platforms\\android-37
    D:\\Dev\\Android\\Sdk\\build-tools\\37.0.0

Run from PowerShell or CMD:
    py -3 setup_android_sdk.py
    python setup_android_sdk.py
    python setup_android_sdk.py -y
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path


ROOT_DEFAULT = Path(r"D:\Dev\Android")
MIN_FREE_BYTES = 2 * 1024 ** 3

CMDLINE_URL = "https://dl.google.com/android/repository/commandlinetools-win-17093898_latest.zip"
CMDLINE_SHA1 = "967ec3b35648fec8bb5720e2745b04073767a1ce"
CMDLINE_REV = "24.0"

JDK_API = (
    "https://api.adoptium.net/v3/assets/feature_releases/21/ga"
    "?architecture=x64&heap_size=normal&image_type=jdk&os=windows"
    "&page=0&page_size=1&project=jdk&vendor=eclipse"
)
JDK_FALLBACK_URL = (
    "https://github.com/adoptium/temurin21-binaries/releases/download/"
    "jdk-21.0.13.1%2B2/OpenJDK21U-jdk_x64_windows_hotspot_21.0.13.1_2.zip"
)
JDK_FALLBACK_SHA256 = "bbebea1469996b276683c9299c227b294f85c847039c82633218186a4ad4fbf2"
JDK_FALLBACK_LABEL = "Temurin 21.0.13.1+2"

PACKAGES = (
    ("platform-tools", "platform-tools", ("platform-tools", "adb.exe"), True),
    ("platforms/android-37", "platforms/android-37", ("platforms", "android-37", "android.jar"), True),
    ("build-tools/37.0.0", "build-tools/37.0.0", ("build-tools", "37.0.0"), True),
)

UA = "AndroidSdkSetup/1.0 (Windows; Python)"


class C:
    reset = "\033[0m"
    bold = "\033[1m"
    dim = "\033[2m"
    green = "\033[38;2;61;220;132m"
    mint = "\033[38;2;187;247;208m"
    white = "\033[97m"
    gray = "\033[38;2;148;163;184m"
    line = "\033[38;2;51;65;85m"
    amber = "\033[38;2;251;191;36m"
    red = "\033[38;2;248;113;113m"
    cyan = "\033[38;2;125;211;252m"


class SetupError(Exception):
    pass


def enable_console() -> None:
    if os.name == "nt":
        try:
            import ctypes

            kernel = ctypes.windll.kernel32
            kernel.SetConsoleOutputCP(65001)
            kernel.SetConsoleCP(65001)
            handle = kernel.GetStdHandle(-11)
            mode = ctypes.c_uint()
            if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel.SetConsoleMode(handle, mode.value | 0x0004)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def tty() -> bool:
    return sys.stdout.isatty()


def rule() -> None:
    print(f"  {C.line}{'─' * 62}{C.reset}")


def banner(root: Path) -> None:
    print()
    print(f"  {C.green}{C.bold}ANDROID SDK{C.reset}  {C.gray}·{C.reset}  {C.white}terminal setup{C.reset}")
    print(f"  {C.mint}Install the build tools from the terminal, without Android Studio{C.reset}")
    rule()
    print(f"  {C.gray}path{C.reset}       {C.white}{root}{C.reset}")
    print(f"  {C.gray}jdk{C.reset}        {C.white}Temurin 21{C.reset}   {C.gray}portable, leaves your current Java alone{C.reset}")
    print(f"  {C.gray}tools{C.reset}      {C.white}cmdline-tools {CMDLINE_REV}{C.reset}")
    print(f"  {C.gray}packages{C.reset}   {C.white}platform-tools  ·  android-37  ·  build-tools 37.0.0{C.reset}")
    rule()
    print()


def step(index: int, total: int, title: str) -> None:
    print(f"  {C.green}{C.bold}{index:02d}{C.reset} {C.gray}/{total:02d}{C.reset}  {C.white}{C.bold}{title}{C.reset}")


def info(text: str) -> None:
    print(f"       {C.gray}{text}{C.reset}")


def ok(text: str) -> None:
    print(f"       {C.green}✓{C.reset}  {text}")


def warn(text: str) -> None:
    print(f"       {C.amber}!{C.reset}  {text}")


def fail(text: str) -> None:
    print(f"       {C.red}✗{C.reset}  {text}")


def fmt_size(n: float) -> str:
    value = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


class Spinner:
    frames = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def __init__(self, message: str) -> None:
        self.message = message
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self) -> "Spinner":
        if not tty():
            info(self.message)
            return self

        def spin() -> None:
            i = 0
            while not self._stop.is_set():
                frame = self.frames[i % len(self.frames)]
                print(
                    f"\r       {C.green}{frame}{C.reset}  {C.gray}{self.message}{C.reset}",
                    end="",
                    flush=True,
                )
                i += 1
                time.sleep(0.08)

        self._thread = threading.Thread(target=spin, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *_) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        if tty():
            print("\r" + " " * (len(self.message) + 12) + "\r", end="", flush=True)


def confirm(message: str, assume_yes: bool) -> bool:
    if assume_yes or not sys.stdin.isatty():
        return True
    answer = input(f"  {C.white}{message}{C.reset} {C.gray}[Y/n]{C.reset} ").strip().lower()
    return answer in ("", "y", "yes")


def open_url(url: str, accept: str = "*/*", timeout: int = 60):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept": accept},
    )
    context = ssl.create_default_context()
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            return urllib.request.urlopen(request, timeout=timeout, context=context)
        except Exception as exc:
            last_error = exc
            if attempt < 3:
                time.sleep(1.2 * attempt)
    raise SetupError(f"Connection failed:\n       {url}\n       {last_error}")


def file_hash(path: Path, algo: str) -> str:
    digest = hashlib.new(algo)
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(url: str, dest: Path, label: str, algo: str | None = None, expected: str | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and algo and expected:
        with Spinner("Checking the cached copy"):
            actual = file_hash(dest, algo)
        if actual.lower() == expected.lower():
            ok(f"Cached  {C.dim}{dest.name}{C.reset}")
            return
        warn("Cached copy is corrupt. Downloading again.")
    elif dest.exists() and not expected:
        ok(f"Cached  {C.dim}{dest.name}{C.reset}")
        return

    partial = dest.with_suffix(dest.suffix + ".part")
    info(label)
    started = time.time()
    last_paint = 0.0
    try:
        with open_url(url) as response, partial.open("wb") as handle:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                handle.write(chunk)
                done += len(chunk)
                now = time.time()
                if tty() and now - last_paint >= 0.08:
                    paint_progress(done, total, started)
                    last_paint = now
                elif not tty() and total and int(done * 10 / total) != int((done - len(chunk)) * 10 / max(total, 1)):
                    info(f"{int(done * 100 / total)}%   {fmt_size(done)}")
    except Exception as exc:
        partial.unlink(missing_ok=True)
        raise SetupError(f"Download interrupted: {exc}") from exc

    if tty():
        size = dest_size(partial)
        paint_progress(size, size, started)
        print()
    partial.replace(dest)

    if algo and expected:
        with Spinner("Verifying checksum"):
            actual = file_hash(dest, algo)
        if actual.lower() != expected.lower():
            dest.unlink(missing_ok=True)
            raise SetupError(f"Checksum does not match the official file ({algo}). Run the script again.")
        ok(f"Checksum ok  {C.dim}{algo}:{actual[:12]}…{C.reset}")
    else:
        ok("Download complete")


def dest_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def paint_progress(done: int, total: int, started: float) -> None:
    width = 26
    ratio = 1.0 if total and done >= total else (done / total if total else 0)
    filled = int(width * ratio)
    bar = "█" * filled + "░" * (width - filled)
    elapsed = max(time.time() - started, 0.001)
    speed = done / elapsed
    if total:
        left = f"{fmt_size(done)} / {fmt_size(total)}"
        pct = f"{int(ratio * 100):3d}%"
    else:
        left = fmt_size(done)
        pct = "    "
    line = f"       {C.green}{bar}{C.reset}  {C.white}{pct}{C.reset}  {left}   {C.gray}{fmt_size(speed)}/s{C.reset}"
    print("\r" + line + "   ", end="", flush=True)


def safe_extract(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            target = (dest / info.filename).resolve()
            if not target.is_relative_to(dest.resolve()):
                raise SetupError(f"Unsafe path inside archive: {info.filename}")
        bundle.extractall(dest)


def resolve_jdk() -> tuple[str, str, str]:
    try:
        with open_url(JDK_API, accept="application/json") as response:
            payload = json.loads(response.read().decode("utf-8"))
        package = payload[0]["binaries"][0]["package"]
        version = payload[0]["release_name"]
        return package["link"], package["checksum"], version
    except Exception as exc:
        warn(f"Could not read the Temurin release list. Using the fallback build. {exc}")
        return JDK_FALLBACK_URL, JDK_FALLBACK_SHA256, JDK_FALLBACK_LABEL


def install_jdk(root: Path, cache: Path) -> Path:
    jdk = root / "jdk"
    java = jdk / "bin" / "java.exe"
    if java.exists():
        code, text = run_capture([str(java), "-version"], env_for(root))
        first = (text.splitlines() or ["java"])[0]
        if code == 0:
            ok(f"Ready  {C.dim}{first}{C.reset}")
            return jdk
        raise SetupError(f"Java at {jdk} does not run. Delete that folder and run the script again.")

    url, digest, label = resolve_jdk()
    archive = cache / "temurin-jdk-21-windows-x64.zip"
    download(url, archive, f"JDK 21   {label}", "sha256", digest)

    staging = root / "_extract_jdk"
    if staging.exists():
        shutil.rmtree(staging)
    with Spinner("Extracting JDK"):
        safe_extract(archive, staging)
        homes = [
            exe.parent.parent
            for exe in staging.rglob("java.exe")
            if exe.parent.name.lower() == "bin"
        ]
    if not homes:
        raise SetupError("Archive does not contain java.exe")
    homes.sort(key=lambda path: len(path.parts))
    if jdk.exists():
        shutil.rmtree(jdk)
    shutil.move(str(homes[0]), str(jdk))
    shutil.rmtree(staging, ignore_errors=True)
    code, text = run_capture([str(java), "-version"], env_for(root))
    if code != 0:
        raise SetupError(text or "java -version failed")
    ok((text.splitlines() or ["java"])[0])
    return jdk


def install_cmdline(sdk: Path, cache: Path) -> Path:
    latest = sdk / "cmdline-tools" / "latest"
    android = latest / "bin" / "android.exe"
    if android.exists() and (latest / "bin" / "sdkmanager.bat").exists():
        revision = read_revision(latest / "source.properties")
        ok(f"Ready  {C.dim}cmdline-tools {revision or CMDLINE_REV}{C.reset}")
        return latest

    archive = cache / "commandlinetools-win.zip"
    download(CMDLINE_URL, archive, f"Command-line Tools {CMDLINE_REV}", "sha1", CMDLINE_SHA1)
    staging = sdk / "_extract_cmdline"
    if staging.exists():
        shutil.rmtree(staging)
    with Spinner(r"Extracting into cmdline-tools\latest"):
        safe_extract(archive, staging)
        inner = staging / "cmdline-tools"
        if not (inner / "bin" / "sdkmanager.bat").exists():
            raise SetupError("Unexpected archive layout. Expected cmdline-tools/bin/sdkmanager.bat")
        latest.parent.mkdir(parents=True, exist_ok=True)
        if latest.exists():
            shutil.rmtree(latest)
        shutil.move(str(inner), str(latest))
    shutil.rmtree(staging, ignore_errors=True)
    ok(rf"sdkmanager  {latest}\bin\sdkmanager.bat")
    return latest


def read_revision(path: Path) -> str:
    if not path.exists():
        return ""
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("Pkg.Revision="):
            return line.split("=", 1)[1].strip()
    return ""


def env_for(root: Path, build_tools: str = "37.0.0") -> dict[str, str]:
    jdk = root / "jdk"
    sdk = root / "Sdk"
    prefixes = [
        str(jdk / "bin"),
        str(sdk / "cmdline-tools" / "latest" / "bin"),
        str(sdk / "platform-tools"),
        str(sdk / "build-tools" / build_tools),
    ]
    env = os.environ.copy()
    env["JAVA_HOME"] = str(jdk)
    env["ANDROID_HOME"] = str(sdk)
    env["ANDROID_SDK_ROOT"] = str(sdk)
    env["PATH"] = os.pathsep.join(prefixes) + os.pathsep + env.get("PATH", "")
    return env


def run_capture(cmd: list[str], env: dict[str, str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        return 1, str(exc)
    return proc.returncode, ((proc.stdout or "") + (proc.stderr or "")).strip()


def run_streaming(cmd: list[str], env: dict[str, str], cwd: Path | None = None) -> tuple[int, list[str]]:
    proc = subprocess.Popen(
        cmd,
        env=env,
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    lines: list[str] = []
    assert proc.stdout is not None
    for raw in proc.stdout:
        line = raw.rstrip()
        lines.append(line)
        if line:
            print(f"       {C.gray}{line}{C.reset}")
    return proc.wait(), lines


def package_installed(sdk: Path, relative: tuple[str, ...]) -> bool:
    return (sdk.joinpath(*relative)).exists()


def package_forms(package: str) -> list[str]:
    forms = [package]
    if "/" in package:
        head, tail = package.rsplit("/", 1)
        if tail[:1].isdigit() and "." in tail:
            forms.append(f"{head}@{tail}")
    return forms


def install_packages(root: Path, tools: Path) -> str:
    sdk = root / "Sdk"
    android = tools / "bin" / "android.exe"
    if not android.exists():
        raise SetupError(rf"Could not find {android}")
    env = env_for(root)
    build_tools_version = "37.0.0"
    pending = [item for item in PACKAGES if not package_installed(sdk, item[2])]
    record_licenses(sdk)
    if not pending:
        ok("All packages are already installed")
        return detect_build_tools(sdk, build_tools_version)
    for label, package, marker, allow_canary in pending:
        info(f"Installing {label}")
        if not install_one(android, sdk, env, package, marker, allow_canary):
            raise SetupError(f"Failed to install {label}")
        ok(label)

    return detect_build_tools(sdk, build_tools_version)


def install_one(
    android: Path,
    sdk: Path,
    env: dict[str, str],
    package: str,
    marker: tuple[str, ...],
    allow_canary: bool,
) -> bool:
    attempts: list[tuple[str, list[str]]] = []
    for form in package_forms(package):
        attempts.append((form, ["sdk", "install", form]))
    if allow_canary:
        for form in package_forms(package):
            attempts.append((form + " (preview)", ["sdk", "install", "--canary", form]))

    last_lines: list[str] = []
    for caption, args in attempts:
        if caption != package:
            info(f"Trying {caption}")
        code, last_lines = invoke_android(android, sdk, env, args)
        if code == 0 and package_installed(sdk, marker):
            return True
    tail = "\n".join(line for line in last_lines[-14:] if line)
    if tail:
        print(f"       {C.red}{tail}{C.reset}")
    return False


def detect_build_tools(sdk: Path, preferred: str) -> str:
    folder = sdk / "build-tools"
    installed = sorted(path.name for path in folder.glob("*") if path.is_dir()) if folder.exists() else []
    if preferred in installed or not installed:
        return preferred
    warn(f"Installed build-tools version is {installed[-1]}")
    return installed[-1]


def record_licenses(sdk: Path) -> None:
    licenses = sdk / "licenses"
    licenses.mkdir(parents=True, exist_ok=True)
    # SHA-1 of the public Android SDK license text. sdkmanager used to write
    # this marker after the license was accepted.
    marker = "24333f8a63b6825ea9c5514f83c2829b004d1fee"
    target = licenses / "android-sdk-license"
    existing = target.read_text(encoding="ascii", errors="ignore") if target.exists() else ""
    if marker not in existing:
        with target.open("a", encoding="ascii") as handle:
            if existing and not existing.endswith("\n"):
                handle.write("\n")
            handle.write(marker + "\n")
    ok("Android SDK license accepted")


def invoke_android(android: Path, sdk: Path, env: dict[str, str], args: list[str]) -> tuple[int, list[str]]:
    cmd = [str(android), f"--sdk={sdk}", *args]
    return run_streaming(cmd, env, cwd=android.parent)


def persist_env(root: Path, build_tools: str) -> None:
    import ctypes
    import winreg

    jdk = str(root / "jdk")
    sdk = str(root / "Sdk")
    values = {
        "JAVA_HOME": jdk,
        "ANDROID_HOME": sdk,
        "ANDROID_SDK_ROOT": sdk,
    }
    path_items = [
        str(root / "jdk" / "bin"),
        str(root / "Sdk" / "cmdline-tools" / "latest" / "bin"),
        str(root / "Sdk" / "platform-tools"),
        str(root / "Sdk" / "build-tools" / build_tools),
    ]
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        current, _typ = read_env(key, "Path")
        parts = [part for part in current.split(";") if part]
        known = {part.rstrip("\\").casefold() for part in parts}
        missing = [part for part in path_items if part.rstrip("\\").casefold() not in known]
        winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, ";".join(missing + parts))

    result = ctypes.c_ulong()
    ctypes.windll.user32.SendMessageTimeoutW(
        0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, ctypes.byref(result)
    )
    ok("Saved JAVA_HOME, ANDROID_HOME, and PATH for your account")
    info("Open terminals keep the old environment. Open a new terminal.")


def read_env(key, name: str) -> tuple[str, int]:
    import winreg

    try:
        value, typ = winreg.QueryValueEx(key, name)
        return str(value), typ
    except FileNotFoundError:
        return "", winreg.REG_EXPAND_SZ


def write_launchers(root: Path, build_tools: str) -> None:
    jdk = root / "jdk"
    sdk = root / "Sdk"
    ps1 = "\n".join(
        [
            f'$env:JAVA_HOME = "{jdk}"',
            f'$env:ANDROID_HOME = "{sdk}"',
            '$env:ANDROID_SDK_ROOT = $env:ANDROID_HOME',
            (
                '$env:Path = "$env:JAVA_HOME\\bin;$env:ANDROID_HOME\\cmdline-tools\\latest\\bin;'
                f'$env:ANDROID_HOME\\platform-tools;$env:ANDROID_HOME\\build-tools\\{build_tools};" + $env:Path'
            ),
            "",
        ]
    )
    cmd = "\n".join(
        [
            "@echo off",
            f'set "JAVA_HOME={jdk}"',
            f'set "ANDROID_HOME={sdk}"',
            'set "ANDROID_SDK_ROOT=%ANDROID_HOME%"',
            (
                "set \"PATH=%JAVA_HOME%\\bin;%ANDROID_HOME%\\cmdline-tools\\latest\\bin;"
                f"%ANDROID_HOME%\\platform-tools;%ANDROID_HOME%\\build-tools\\{build_tools};%PATH%\""
            ),
            "",
        ]
    )
    (root / "env.ps1").write_text(ps1, encoding="utf-8")
    (root / "env.cmd").write_text(cmd, encoding="utf-8")


def gradle_sdk_dir(sdk: Path) -> str:
    text = str(sdk).replace("/", "\\")
    return text.replace("\\", "\\\\").replace(":", "\\:")


def first_line(text: str, fallback: str) -> str:
    for line in text.splitlines():
        clean = line.strip()
        if clean and "deprecated" not in clean.lower() and not clean.lower().startswith("warning"):
            return clean
    return fallback


def verify(root: Path, tools: Path, build_tools: str) -> list[tuple[str, str]]:
    env = env_for(root, build_tools)
    rows: list[tuple[str, str]] = []
    checks = [
        ("java", [str(root / "jdk" / "bin" / "java.exe"), "-version"]),
        ("sdk", [str(tools / "bin" / "android.exe"), "--version"]),
        ("adb", [str(root / "Sdk" / "platform-tools" / "adb.exe"), "version"]),
    ]
    for name, cmd in checks:
        code, text = run_capture(cmd, env)
        if code != 0:
            raise SetupError(f"{name} failed to run\n{text}")
        label = first_line(text, name)
        ok(f"{name:<11} {label}")
        rows.append((name, label))
    return rows


def summary(root: Path, build_tools: str, versions: list[tuple[str, str]]) -> None:
    sdk = root / "Sdk"
    print()
    print(f"  {C.green}{C.bold}Installed{C.reset}")
    rule()
    facts = [
        ("JAVA_HOME", str(root / "jdk")),
        ("ANDROID_HOME", str(sdk)),
        ("build-tools", str(sdk / "build-tools" / build_tools)),
        ("platform", str(sdk / "platforms" / "android-37")),
    ]
    width = max(len(key) for key, _ in facts)
    for key, value in facts:
        print(f"  {C.gray}{key:<{width}}{C.reset}  {C.white}{value}{C.reset}")
    print()
    for key, value in versions:
        print(f"  {C.green}✓{C.reset}  {C.gray}{key:<11}{C.reset} {value}")
    rule()
    print(f"  {C.white}{C.bold}This terminal{C.reset}  {C.gray}run one of these, or open a new terminal{C.reset}")
    print(f"  {C.cyan}PowerShell{C.reset}   . {root}\\env.ps1")
    print(f"  {C.cyan}CMD{C.reset}          call {root}\\env.cmd")
    print()
    print(f"  {C.white}{C.bold}Build a project{C.reset}")
    print(f"  {C.gray}Gradle and Kotlin are not installed globally. The project brings the Gradle Wrapper.{C.reset}")
    print(f"  {C.white}gradlew.bat assembleDebug{C.reset}")
    print(f"  {C.gray}APK{C.reset}   app\\build\\outputs\\apk\\debug\\app-debug.apk")
    print()
    print(f"  {C.white}local.properties{C.reset}")
    print(f"  {C.mint}sdk.dir={gradle_sdk_dir(sdk)}{C.reset}")
    print()


def preflight(root: Path) -> None:
    if os.name != "nt":
        raise SetupError("This script is for Windows. D:\\Dev\\Android is a Windows path.")
    if sys.version_info < (3, 9):
        raise SetupError("Python 3.9 or newer is required.")
    drive = Path(root.anchor)
    if not drive.exists():
        raise SetupError(f"Drive {drive} does not exist.")
    try:
        root.mkdir(parents=True, exist_ok=True)
        probe = root / ".write_test"
        probe.write_text("ok", encoding="ascii")
        probe.unlink()
    except OSError as exc:
        raise SetupError(f"Cannot write to {root}\n       {exc}") from exc
    free = shutil.disk_usage(drive).free
    info(f"Free space on {drive}   {fmt_size(free)}")
    if free < MIN_FREE_BYTES:
        raise SetupError("At least 2 GB of free space is required.")
    if free < 4 * 1024 ** 3:
        warn("Less than 4 GB free. Install can continue, but space will be tight.")
    else:
        ok("Enough free space")


def demo(root: Path) -> None:
    banner(root)
    step(1, 5, "Check this PC")
    info(r"Free space on D:\   86.4 GB")
    ok("Enough free space")
    print()
    step(2, 5, "JDK 21")
    info("JDK 21   Temurin 21.0.13.1+2")
    print(f"       {C.green}{'█' * 26}{C.reset}   100%  196.0 / 196.0 MB   {C.gray}18.4 MB/s{C.reset}")
    ok("Checksum ok  sha256:bbebea146999…")
    ok('openjdk version "21.0.13" 2025-10-21 LTS')
    print()
    step(3, 5, "Android Command-line Tools")
    print(f"       {C.green}{'█' * 18}{'░' * 8}{C.reset}    69%   98.2 / 141.5 MB   {C.gray}11.0 MB/s{C.reset}")
    print()
    ok(r"sdkmanager  D:\Dev\Android\Sdk\cmdline-tools\latest\bin\sdkmanager.bat")
    print()
    step(4, 5, "SDK packages")
    ok("platform-tools")
    ok("platforms/android-37")
    ok("build-tools/37.0.0")
    print()
    step(5, 5, "Verify")
    versions = [
        ("java", 'openjdk version "21.0.13" 2025-10-21 LTS'),
        ("sdk", "Android CLI"),
        ("adb", "Android Debug Bridge version 1.0.41"),
    ]
    summary(root, "37.0.0", versions)
    print(f"  {C.gray}Preview only. Nothing was downloaded.{C.reset}")
    print()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Install the Android SDK at D:\\Dev\\Android without Android Studio"
    )
    parser.add_argument("--root", default=str(ROOT_DEFAULT), help="install directory")
    parser.add_argument("-y", "--yes", action="store_true", help="continue without asking")
    parser.add_argument("--demo", action="store_true", help="print the terminal layout and exit")
    return parser.parse_args()


def main() -> int:
    enable_console()
    args = parse_args()
    root = Path(args.root)
    if args.demo:
        demo(root)
        return 0

    banner(root)
    total = 5
    try:
        step(1, total, "Check this PC")
        preflight(root)
        print()
        if not confirm("Install the tools at this path?", args.yes):
            info("Cancelled.")
            return 0

        cache = root / "_cache"
        cache.mkdir(parents=True, exist_ok=True)

        print()
        step(2, total, "JDK 21")
        install_jdk(root, cache)

        print()
        step(3, total, "Android Command-line Tools")
        tools = install_cmdline(root / "Sdk", cache)

        print()
        step(4, total, "SDK packages")
        info("Accept the Android SDK license, then download the packages")
        build_tools = install_packages(root, tools)
        persist_env(root, build_tools)
        write_launchers(root, build_tools)

        print()
        step(5, total, "Verify")
        versions = verify(root, tools, build_tools)
    except SetupError as exc:
        print()
        fail(str(exc))
        print()
        return 1
    except KeyboardInterrupt:
        print()
        warn("Stopped. Run the script again and it will resume from what is already there.")
        print()
        return 130

    summary(root, build_tools, versions)
    return 0


if __name__ == "__main__":
    sys.exit(main())
