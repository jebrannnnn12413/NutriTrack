"""Local administrator tool. The database contains every account on this server."""

import argparse
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = Path(os.getenv("NUTRITRACK_DB", ROOT / "data" / "nutritrack.db"))


def copy_database(source, destination):
    if not source.is_file():
        raise ValueError("No database at " + str(source))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src:
        tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"users", "food_log", "profiles", "foods"} <= tables:
            raise ValueError("Not a NutriTrack database.")
        with destination.open("xb"):
            pass
        try:
            destination.chmod(0o600)
            with closing(sqlite3.connect(destination)) as out:
                src.backup(out)
                if (
                    out.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
                    or out.execute("PRAGMA foreign_key_check").fetchone()
                ):
                    raise ValueError("Database integrity check failed.")
        except Exception:
            destination.unlink(missing_ok=True)
            raise
    return destination


def restore(source, db=DATABASE):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if any(Path(str(db) + ext).exists() for ext in ("-wal", "-shm", "-journal")):
        raise ValueError("Close the server and check pending SQLite transactions.")
    temp = db.with_name("restore-" + stamp + ".db")
    copy_database(source, temp)
    try:
        previous = (
            copy_database(db, db.parent / "backups" / ("previous-" + stamp + ".db"))
            if db.exists()
            else None
        )
        temp.replace(db)
        return previous
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        if args.restore:
            previous = restore(args.restore)
            print("Restored", DATABASE, "Previous database saved at", previous)
        else:
            out = args.output or DATABASE.parent / "backups" / datetime.now().strftime(
                "diary-%Y%m%d-%H%M%S.db"
            )
            print("Backup saved at", copy_database(DATABASE, out))
    except (OSError, ValueError, sqlite3.Error) as e:
        parser.error(str(e))
