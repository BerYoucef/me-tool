#!/usr/bin/env python3
"""GitMe - a friendly terminal helper for Git and GitHub.

Usage:
    python gitme.py                 interactive menu (current folder)
    python gitme.py status          show changes
    python gitme.py up "message"    commit and push everything
    python gitme.py pull            download the latest changes
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------- style
os.system("")  # enables ANSI colors on Windows
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

R, B, DIM = "\033[0m", "\033[1m", "\033[2m"
RED, GRN, YEL, CYN, MAG = (f"\033[9{n}m" for n in (1, 2, 3, 6, 5))


def ok(msg):    print(f"{GRN}  ✔ {msg}{R}")
def err(msg):   print(f"{RED}  ✘ {msg}{R}")
def warn(msg):  print(f"{YEL}  ! {msg}{R}")
def info(msg):  print(f"{DIM}  {msg}{R}")
def title(msg): print(f"\n{B}{CYN}── {msg} {'─' * max(3, 46 - len(msg))}{R}")


def ask(prompt, default=""):
    hint = f" {DIM}[{default}]{R}" if default else ""
    return input(f"{MAG}  ? {R}{prompt}{hint}: ").strip() or default


def confirm(prompt):
    return ask(f"{prompt} (y/N)").lower() in ("y", "yes")


# ---------------------------------------------------------------- git helpers
BASE = ["git", "-c", "core.quotepath=false"]


def git(*args):
    """Run git quietly and return (success, output)."""
    p = subprocess.run(BASE + list(args), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return p.returncode == 0, (p.stdout if p.returncode == 0 else p.stderr).rstrip()


def run(*args):
    """Run git with live output (progress bars, login window)."""
    return subprocess.run(BASE + list(args)).returncode == 0


def is_repo():
    return git("rev-parse", "--is-inside-work-tree")[0]


def has_commits():
    return git("rev-parse", "--verify", "-q", "HEAD")[0]


def branch():
    return git("branch", "--show-current")[1] or "(detached)"


def remote_url():
    good, out = git("remote", "get-url", "origin")
    return out if good else ""


def need_repo():
    if is_repo():
        return True
    err("This folder is not a Git repository. Use 'Connect folder' or 'Clone'.")
    return False


def ensure_identity():
    for key, label in (("user.name", "Your name"), ("user.email", "Your GitHub email")):
        if not git("config", key)[1]:
            value = ask(label)
            if value:
                git("config", "--global", key, value)


# ---------------------------------------------------------------- basic actions
def status():
    if not need_repo():
        return False
    title("Status")
    out = git("status", "--porcelain", "-uall")[1]
    if not out:
        ok("Nothing changed.")
        return False
    names = {"?": (GRN, "new"), "A": (GRN, "new"), "M": (YEL, "modified"),
             "D": (RED, "deleted"), "R": (CYN, "renamed"), "U": (RED, "CONFLICT")}
    for line in out.splitlines():
        code = line[:2].strip()[:1]
        color, label = names.get(code, (R, code))
        print(f"    {color}{label:<10}{R}{line[3:]}")
    return True


def risky_files():
    out = git("ls-files", "--others", "--modified", "--exclude-standard", "--full-name")[1]
    root = Path(git("rev-parse", "--show-toplevel")[1])
    found = []
    for name in out.splitlines():
        path, low = root / name, Path(name).name.lower()
        if low.startswith(".env") or low.endswith((".pem", ".key", ".jks")) \
                or "secret" in low or "token" in low:
            found.append(f"{name}  (may contain secrets)")
        elif path.is_file() and path.stat().st_size > 100 * 1024 * 1024:
            found.append(f"{name}  (over 100 MB, GitHub will reject it)")
    return found


def upload(message=""):
    if not need_repo():
        return
    pending = status()
    if pending:
        for item in risky_files():
            warn(item)
        if not confirm("Upload these changes?"):
            return
        ensure_identity()
        message = message or ask("Commit message", "Update files")
        git("add", "-A")
        good, out = git("commit", "-m", message)
        if not good:
            return err(out or "Commit failed.")
        ok("Changes saved (committed).")
    if not remote_url():
        return warn("No GitHub link yet. Use 'Connect folder'.")
    if not has_commits():
        return warn("Nothing to push yet.")
    if run("push", "-u", "origin", "HEAD"):
        ok("Uploaded to GitHub.")
    else:
        err("Push failed. If GitHub has newer changes, run 'Pull' first.")


def pull():
    if not need_repo():
        return
    title("Pull")
    if run("pull", "--rebase", "--autostash"):
        ok("Up to date.")
    else:
        git("rebase", "--abort")
        err("Pull failed (see the message above). Any started rebase was cancelled.")


def clone():
    title("Clone a repository")
    url = ask("Repository URL")
    if url and run("clone", url):
        name = url.rstrip("/").split("/")[-1].removesuffix(".git")
        os.chdir(name)
        ok(f"Cloned. Now working in {Path.cwd()}")


def connect():
    """Link an existing local folder to an existing GitHub repository."""
    title("Connect this folder to GitHub")
    info(str(Path.cwd()))
    url = ask("Repository URL", remote_url())
    if not url:
        return
    if not Path(".git").exists() and not confirm("Turn THIS folder into a repository?"):
        return
    git("init")
    if not git("remote", "add", "origin", url)[0]:
        git("remote", "set-url", "origin", url)
    if has_commits():
        return ok("GitHub link updated.")
    if not run("fetch", "origin"):
        return err("Could not reach the repository. Check the URL and your login.")

    name = "main"
    for line in git("ls-remote", "--symref", "origin", "HEAD")[1].splitlines():
        if line.startswith("ref:"):
            name = line.split()[1].removeprefix("refs/heads/")
    git("symbolic-ref", "HEAD", f"refs/heads/{name}")

    if git("rev-parse", "--verify", "-q", f"origin/{name}")[0]:
        # Take GitHub's history but keep your local files untouched.
        git("reset", "-q", f"origin/{name}")
        missing = git("ls-files", "--deleted", "-z")[1]
        for f in filter(None, missing.split("\0")):
            git("checkout", "--", f)  # download files you only have on GitHub
        git("branch", f"--set-upstream-to=origin/{name}")
    ok("Connected. Check 'Status' to see how your files differ from GitHub.")


def create_repo():
    title("Create a new GitHub repository")
    if not shutil.which("gh"):
        warn("This needs GitHub CLI:  winget install GitHub.cli   then:  gh auth login")
        return info("Or create it on github.com/new, then use 'Connect folder'.")
    name = ask("Repository name", Path.cwd().name)
    visibility = "--public" if confirm("Make it public?") else "--private"
    if not confirm(f"Create '{name}' from {Path.cwd()}?"):
        return
    git("init", "-b", "main") if not is_repo() else None
    ensure_identity()
    if subprocess.run(["gh", "repo", "create", name, visibility,
                       "--source", ".", "--remote", "origin"]).returncode == 0:
        ok("Repository created.")
        upload("Initial commit")


# ---------------------------------------------------------------- advanced actions
def history():
    if need_repo():
        title("Last 15 commits")
        run("log", "-15", "--graph", "--color", "--date=relative",
            "--pretty=format:%C(yellow)%h%Creset %s %C(dim)(%ad, %an)%Creset%C(auto)%d")
        print()


def diff():
    if need_repo():
        title("Differences (press q to quit)")
        run("diff", "--color", "HEAD") if has_commits() else run("diff", "--color")


def branches():
    if not need_repo():
        return
    title("Branches")
    run("branch", "-a")
    choice = ask("[s]witch, [n]ew, [m]erge into current, Enter to go back").lower()
    if choice not in ("s", "n", "m"):
        return
    name = ask("Branch name")
    if not name:
        return
    args = {"s": ["switch", name], "n": ["switch", "-c", name], "m": ["merge", name]}
    if run(*args[choice]):
        ok("Done.")
    elif choice == "m":
        git("merge", "--abort")
        err("Merge failed and was cancelled.")


def stash():
    if not need_repo():
        return
    title("Stash (set changes aside temporarily)")
    choice = ask("[s]ave, [r]estore, [l]ist").lower()
    args = {"s": ["stash", "push", "-u"], "r": ["stash", "pop"], "l": ["stash", "list"]}
    if choice in args:
        run(*args[choice])


def undo():
    if not need_repo():
        return
    title("Undo")
    print("    1) Undo last commit (keeps your files)")
    print("    2) Discard changes in one file")
    print("    3) Revert last commit (safe after push)")
    choice = ask("Choose")
    if choice == "1":
        if git("branch", "-r", "--contains", "HEAD")[1]:
            return warn("That commit is already on GitHub. Use option 3.")
        good, out = git("reset", "--soft", "HEAD~1")
        ok("Commit undone.") if good else err("Cannot undo the first commit.")
    elif choice == "2" and status():
        name = ask("File path (as shown above)")
        if name and confirm(f"Permanently lose changes in '{name}'?"):
            good, out = git("restore", "--staged", "--worktree", "--", f":/{name}")
            ok("Restored.") if good else err(out)
    elif choice == "3" and confirm("Create a commit that reverses the last one?"):
        ensure_identity()
        if run("revert", "--no-edit", "HEAD"):
            ok("Reverted. Use 'Upload' to send it.")


def change_folder():
    path = ask("Folder path").strip('"')
    if path and Path(path).is_dir():
        os.chdir(path)
    elif path:
        err("Folder not found.")


# ---------------------------------------------------------------- account
def gcm(*args):
    """Git Credential Manager (included with Git for Windows)."""
    return run("credential-manager", *args)


def account():
    title("GitHub account")
    info(f"Name  : {git('config', '--global', 'user.name')[1] or 'not set'}")
    info(f"Email : {git('config', '--global', 'user.email')[1] or 'not set'}")
    print("\n    1) Set username and email   (shown on your commits)")
    print("    2) Log in to GitHub         (opens your browser)")
    print("    3) Show logged-in accounts")
    print("    4) Log out")
    choice = ask("Choose, or Enter to go back")
    has_gcm = git("credential-manager", "--version")[0]

    if choice == "1":
        for key, label in (("user.name", "Username"), ("user.email", "Email")):
            value = ask(label, git("config", "--global", key)[1])
            if value:
                git("config", "--global", key, value)
        ok("Saved.")
    elif choice not in ("2", "3", "4"):
        return
    elif has_gcm:
        if choice == "2":
            ok("Logged in.") if gcm("github", "login") else err("Login failed.")
        elif choice == "3":
            gcm("github", "list")
        else:
            gcm("github", "list")
            name = ask("Account to log out")
            if name and gcm("github", "logout", name):
                ok("Logged out.")
    elif shutil.which("gh"):
        action = {"2": "login", "3": "status", "4": "logout"}[choice]
        if subprocess.run(["gh", "auth", action]).returncode == 0 and choice == "2":
            subprocess.run(["gh", "auth", "setup-git"])
    else:
        warn("No login helper found. Reinstall Git:  winget install Git.Git")


IGNORE_DEFAULTS = ["__pycache__/", "*.pyc", ".venv/", "venv/", "build/", "dist/",
                   ".env", "*.log", ".vscode/", ".idea/", "Thumbs.db", "desktop.ini"]


def gitignore():
    title(".gitignore (files Git should not upload)")
    root = Path(git("rev-parse", "--show-toplevel")[1]) if is_repo() else Path.cwd()
    path = root / ".gitignore"
    old = path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""
    for line in old.splitlines():
        print(f"    {line}")
    print("\n    1) Add common Python / Windows rules")
    print("    2) Add a file or folder      (e.g. notes.txt, temp/, *.zip)")
    choice = ask("Choose, or Enter to go back")
    if choice == "1":
        wanted = IGNORE_DEFAULTS
    elif choice == "2":
        wanted = [ask("Name or pattern").replace("\\", "/")]
    else:
        return
    new = [rule for rule in wanted if rule and rule not in old.splitlines()]
    if not new:
        return info("Nothing new to add.")
    gap = "\n" if old and not old.endswith("\n") else ""
    with path.open("a", encoding="utf-8") as f:
        f.write(gap + "\n".join(new) + "\n")
    ok(f"Added {len(new)} rule(s) to {path}")

    # Rules don't affect files Git already tracks, so offer to stop tracking them.
    if is_repo():
        listed = git("ls-files", "-ci", "--exclude-standard", "-z")[1]
        tracked = [f for f in listed.split("\0") if f]
        if tracked:
            for f in tracked:
                warn(f"already tracked: {f}")
            if confirm("Remove them from GitHub on next upload? (kept on your PC)"):
                git("rm", "--cached", "-q", "--", *tracked)
                ok("Done. Now use 'Upload'.")


# ---------------------------------------------------------------- menu
MENU = [
    ("ACCOUNT", [
        ("L", "Login / account", account, "Set name and email, sign in to GitHub")]),
    ("BASIC", [
        ("1", "Status", status, "See which files changed"),
        ("2", "Upload", upload, "Save your changes and send them to GitHub"),
        ("3", "Pull", pull, "Download the newest version from GitHub"),
        ("4", "Clone", clone, "Copy a GitHub repository to this PC"),
        ("5", "Connect folder", connect, "Link this folder to an existing repository"),
        ("6", "New repository", create_repo, "Create a repository on GitHub from here")]),
    ("ADVANCED", [
        ("7", "History", history, "List your last 15 commits"),
        ("8", "Differences", diff, "See the changed lines inside files"),
        ("9", "Branches", branches, "Work on a separate copy, then merge it"),
        ("10", "Stash", stash, "Hide changes for now, bring them back later"),
        ("11", "Undo / revert", undo, "Cancel a commit or a file change"),
        ("12", "Change folder", change_folder, "Work on another project"),
        ("13", "Gitignore", gitignore, "Choose files that are never uploaded")]),
]


def show_menu():
    print(f"\n{CYN}{B}╭{'─' * 50}╮\n│{'G I T M E':^50}│\n╰{'─' * 50}╯{R}")
    info(f"User   : {git('config', 'user.name')[1] or 'not set (press L)'}")
    info(f"Folder : {Path.cwd()}")
    if is_repo():
        info(f"Branch : {branch()}")
        info(f"Remote : {remote_url() or 'not connected'}")
    else:
        info("Not a repository yet")
    for group, items in MENU:
        print(f"\n  {B}{YEL}{group}{R}")
        for key, label, _, about in items:
            print(f"    {CYN}{key:>2}{R}  {label:<17}{DIM}{about}{R}")
    print(f"    {CYN} 0{R}  Exit")


def main():
    if not shutil.which("git"):
        err("Git is not installed. Run:  winget install Git.Git")
        sys.exit(1)

    if len(sys.argv) > 1:
        cmd = sys.argv[1].lower()
        if cmd == "status":
            status()
        elif cmd == "up":
            upload(" ".join(sys.argv[2:]))
        elif cmd == "pull":
            pull()
        else:
            print(__doc__)
        return

    actions = {key: func for _, items in MENU for key, _, func, _ in items}
    while True:
        show_menu()
        choice = ask("Choose").upper()
        if choice == "0":
            break
        if choice in actions:
            actions[choice]()
            input(f"\n{DIM}  Press Enter to continue...{R}")
        else:
            err("Unknown option.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print(f"\n{DIM}  Bye.{R}")
