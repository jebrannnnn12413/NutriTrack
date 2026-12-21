"""Owner-configured backups. Never write a plaintext database to the sync folder."""

import logging
from threading import Event, Thread

from ai.config import get_secret
from database.db import get_db_path


def start():
    folder = get_secret("NT_BACKUP_DIR")
    key = get_secret("NT_BACKUP_KEY")
    if not (folder and key):
        return
    wait = Event()

    def run():
        from scripts.protected_backup import snapshot

        while True:
            try:
                snapshot(get_db_path(), folder, key)
            except Exception as error:
                logging.error(
                    "Encrypted backup failed (%s). Check backup directory and key.",
                    type(error).__name__,
                )
            wait.wait(3600)

    Thread(target=run, name="daily-backup", daemon=True).start()
