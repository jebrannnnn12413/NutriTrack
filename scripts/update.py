"""Fast-forward an existing NutriTrack checkout without replacing local data."""

import subprocess
from datetime import datetime
from pathlib import Path

from diary_backup import DATABASE, copy_database

ROOT = Path(__file__).resolve().parents[1]


def git(*args, capture=True):
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        check=True,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE if capture else None,
    )
    return (result.stdout or "").strip()


def private_path(name):
    path = name.casefold()
    base = path.rsplit("/", 1)[-1]
    return (
        (base.startswith(".env") and base != ".env.example")
        or base == "secrets.toml"
        or base.endswith((".pem", ".key", ".pfx", ".p12"))
        or ".db" in base
        or ".sqlite" in base
        or path.startswith(("data/backups/", ".venv/", ".venv-nutritrack/"))
    )


def update():
    if not (ROOT / ".git").exists():
        raise ValueError("This folder is not connected to Git. See the Git setup in README.md.")
    if git("branch", "--show-current") != "main":
        raise ValueError("Switch to main before updating.")
    if git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("Local code edits found. Save or commit your changes before updating.")
    git("fetch", "--no-tags", "origin", "main", capture=False)
    revision = git("rev-parse", "FETCH_HEAD")
    if git("rev-parse", "HEAD") == revision:
        print("NutriTrack is up to date.")
        return
    if git("merge-base", "HEAD", revision) != git("rev-parse", "HEAD"):
        raise ValueError("The branches have diverged. No files were replaced.")
    names = git("ls-tree", "-rz", "--name-only", revision).split("\0")
    if any(private_path(name) for name in names):
        raise ValueError("The incoming version tracks a private path. Update stopped.")
    if DATABASE.exists():
        filename = datetime.now().strftime("before-update-%Y%m%d-%H%M%S-%f.db")
        backup = copy_database(DATABASE, DATABASE.parent / "backups" / filename)
        print("Local backup saved at", backup, flush=True)
    git("merge", "--ff-only", "--no-overwrite-ignore", revision, capture=False)
    print("Updated to", revision[:10], ". Start NutriTrack as usual.")


if __name__ == "__main__":
    try:
        update()
    except subprocess.CalledProcessError:
        raise SystemExit("Git could not finish the update. Review its message above.")
    except FileNotFoundError:
        raise SystemExit("Install Git for Windows and reopen the updater.")
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
