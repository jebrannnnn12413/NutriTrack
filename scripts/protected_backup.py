"""Opt-in, encrypted daily copies for an owner-controlled backup directory."""

import argparse
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.fernet import Fernet

from scripts.diary_backup import copy_database


def snapshot(source, folder, key, day=None):
    cipher = Fernet(key)
    day = day or date.today()
    out = Path(folder) / ("nutritrack-" + day.isoformat() + ".ntbackup")
    if out.exists():
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        source_copy = copy_database(Path(source), Path(tmp) / "diary.db")
        data = cipher.encrypt(source_copy.read_bytes())
    tmp_file = out.with_suffix(".partial")
    tmp_file.write_bytes(data)
    tmp_file.replace(out)
    return out


def decrypt(source, destination, key):
    data = Fernet(key).decrypt(Path(source).read_bytes())
    with TemporaryDirectory() as tmp:
        db = Path(tmp) / "check.db"
        db.write_bytes(data)
        return copy_database(db, Path(destination))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-key", action="store_true")
    parser.add_argument("--decrypt", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.new_key:
        print(Fernet.generate_key().decode())
    elif args.decrypt and args.out:
        from ai.config import get_secret

        print(decrypt(args.decrypt, args.out, get_secret("NT_BACKUP_KEY")))
    else:
        parser.error("Choose --new-key or --decrypt BACKUP --out NEW_FILE")
