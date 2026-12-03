"""Database schema and connection helpers for the Bac2 English course content.

Configuration (environment variables, no secrets in code):
  DB_PATH  - path to the SQLite file (default: test.db, next to this file's cwd)
"""
import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.environ.get("DB_PATH", "test.db")

# Section types the app knows how to render, with the fields each one must have
# (besides "type" and "title", which every section has).
SECTION_FIELDS = {
    "video": ["url"],
    "quiz": ["questions"],
    "text": ["body"],
    "vocabulary": ["items"],
    "pronunciation": ["prompts"],
    "end_test": ["questions"],
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS units (
    id        TEXT PRIMARY KEY,          -- e.g. "u1", derived from "Unit 1"
    number    INTEGER NOT NULL UNIQUE,   -- 1, 2, ... used for ordering
    label     TEXT NOT NULL,             -- "Unit 1" as written in the JSON
    title     TEXT NOT NULL,
    note      TEXT
);

CREATE TABLE IF NOT EXISTS lessons (
    id        TEXT PRIMARY KEY,          -- e.g. "u1-l1" from the JSON
    unit_id   TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
    position  INTEGER NOT NULL,          -- order inside the unit, from 0
    title     TEXT NOT NULL,
    UNIQUE (unit_id, position)
);

CREATE TABLE IF NOT EXISTS sections (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    position  INTEGER NOT NULL,          -- order inside the lesson, from 0
    type      TEXT NOT NULL CHECK (type IN ('video','quiz','text','vocabulary','pronunciation','end_test')),
    title     TEXT NOT NULL,
    content   TEXT NOT NULL,             -- JSON: the type-specific fields (url, questions, body, items, prompts)
    UNIQUE (lesson_id, position)
);

CREATE TABLE IF NOT EXISTS unit_extras (
    unit_id   TEXT NOT NULL REFERENCES units(id) ON DELETE CASCADE,
    kind      TEXT NOT NULL CHECK (kind IN ('functions','writing')),
    title     TEXT NOT NULL,
    content   TEXT NOT NULL,             -- JSON: {"phrases": [...]} or {"guide": "..."}
    PRIMARY KEY (unit_id, kind)
);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def open_db():
    """Connection that is always closed afterwards (sqlite3's own `with` only commits)."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()
