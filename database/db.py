"""SQLite schema and transaction boundaries."""

import os
import sqlite3
from contextlib import contextmanager

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "nutritrack.db")
SCHEMA_VERSION = 2


def get_db_path():
    """The database file. Tests set the NUTRITRACK_DB environment variable to use a temporary file."""
    return os.environ.get("NUTRITRACK_DB", DEFAULT_DB_PATH)


@contextmanager
def connection():
    """Commit on success and roll back the whole operation on error."""
    path = get_db_path()
    folder = os.path.dirname(path)
    if folder != "":
        os.makedirs(folder, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash   TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id         INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    display_name    TEXT NOT NULL DEFAULT '',
    age             INTEGER,
    sex             TEXT,
    height_cm       REAL,
    weight_kg       REAL,
    activity_level  TEXT NOT NULL DEFAULT 'moderate',
    goal            TEXT NOT NULL DEFAULT 'maintain',
    diet_type       TEXT NOT NULL DEFAULT 'non_vegetarian',
    calorie_target  INTEGER NOT NULL DEFAULT 2000,
    protein_target  INTEGER NOT NULL DEFAULT 100,
    carbs_target    INTEGER NOT NULL DEFAULT 250,
    fat_target      INTEGER NOT NULL DEFAULT 65
);

CREATE TABLE IF NOT EXISTS foods (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name          TEXT NOT NULL COLLATE NOCASE,
    category      TEXT NOT NULL,
    calories      REAL NOT NULL,
    protein       REAL NOT NULL,
    carbs         REAL NOT NULL,
    fat           REAL NOT NULL,
    fibre         REAL,
    sugar         REAL,
    sodium        REAL,
    diet_type     TEXT NOT NULL DEFAULT 'non_vegetarian',
    serving_g     REAL,
    source        TEXT NOT NULL DEFAULT 'seed',
    external_id   TEXT NOT NULL DEFAULT '',
    UNIQUE (owner_user_id, name)
);

CREATE TABLE IF NOT EXISTS food_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    log_date   TEXT NOT NULL,
    log_time   TEXT NOT NULL DEFAULT '',
    food_name  TEXT NOT NULL,
    category   TEXT NOT NULL DEFAULT '',
    quantity_g REAL NOT NULL,
    calories   REAL NOT NULL,
    protein    REAL NOT NULL,
    carbs      REAL NOT NULL,
    fat        REAL NOT NULL,
    fibre      REAL,
    source     TEXT NOT NULL DEFAULT 'manual'
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_barcode ON foods(owner_user_id, external_id) WHERE source='barcode';
CREATE INDEX IF NOT EXISTS idx_food_log_user_date ON food_log (user_id, log_date);
"""


def initialize_database():
    """Create the tables if they do not exist yet. Safe to call every time the app starts."""
    with connection() as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError("This diary needs a newer version of NutriTrack.")
        conn.executescript(SCHEMA)
        if not version:
            conn.execute("PRAGMA user_version = 1")
