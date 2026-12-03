"""Import unit JSON files (unit1.json, unit2.json, ...) into the database.

Usage:
  python import_content.py                      # every unit*.json in CONTENT_DIR
  python import_content.py path/to/unit2.json   # specific files

Idempotent: each unit is replaced as a whole inside one transaction, so running
the import again never duplicates rows, and lessons/sections removed from the
JSON are removed from the database too. The JSON files are only read, never changed.

Environment variables:
  DB_PATH      - SQLite file (default: test.db)
  CONTENT_DIR  - folder scanned when no files are given (default: bac2-app-v58/data)
"""
import glob
import json
import os
import re
import sqlite3
import sys

from content_db import SECTION_FIELDS, connect, init_schema

CONTENT_DIR = os.environ.get("CONTENT_DIR", os.path.join("bac2-app-v58", "data"))


class ContentError(ValueError):
    pass


def _require(obj: dict, keys: list[str], where: str) -> None:
    missing = [k for k in keys if k not in obj]
    if missing:
        raise ContentError(f"{where}: missing field(s) {missing}")


def _check_questions(questions: list, where: str) -> None:
    if not isinstance(questions, list) or not questions:
        raise ContentError(f"{where}: 'questions' must be a non-empty list")
    for i, q in enumerate(questions):
        w = f"{where} question {i}"
        _require(q, ["q", "options", "answer"], w)
        opts = q["options"]
        if not isinstance(opts, list) or len(opts) != 4:
            raise ContentError(f"{w}: 'options' must have exactly 4 choices")
        if not isinstance(q["answer"], int) or not 0 <= q["answer"] < len(opts):
            raise ContentError(f"{w}: 'answer' must be an index between 0 and {len(opts) - 1}")


def validate(data: dict, source: str) -> int:
    """Check the file's structure; return the unit number."""
    _require(data, ["unit", "title", "lessons"], source)
    m = re.search(r"\d+", str(data["unit"]))
    if not m:
        raise ContentError(f"{source}: cannot read a unit number from {data['unit']!r}")

    seen = set()
    for li, lesson in enumerate(data["lessons"]):
        lw = f"{source} lesson {li}"
        _require(lesson, ["id", "title", "sections"], lw)
        if lesson["id"] in seen:
            raise ContentError(f"{lw}: duplicate lesson id {lesson['id']!r}")
        seen.add(lesson["id"])
        for si, sec in enumerate(lesson["sections"]):
            sw = f"{lw} ({lesson['id']}) section {si}"
            _require(sec, ["type", "title"], sw)
            if sec["type"] not in SECTION_FIELDS:
                raise ContentError(f"{sw}: unknown type {sec['type']!r}; allowed: {sorted(SECTION_FIELDS)}")
            _require(sec, SECTION_FIELDS[sec["type"]], sw)
            if sec["type"] in ("quiz", "end_test"):
                _check_questions(sec["questions"], sw)

    fw = data.get("functions_and_writing")
    if fw is not None:
        if "functions" in fw:
            _require(fw["functions"], ["title", "phrases"], f"{source} functions")
        if "writing" in fw:
            _require(fw["writing"], ["title", "guide"], f"{source} writing")
    return int(m.group())


def import_unit(conn, data: dict, source: str) -> str:
    number = validate(data, source)
    unit_id = f"u{number}"
    with conn:  # one transaction per unit: all or nothing
        # Replacing the unit row cascades to its lessons, sections and extras.
        conn.execute("DELETE FROM units WHERE id = ?", (unit_id,))
        conn.execute(
            "INSERT INTO units (id, number, label, title, note) VALUES (?, ?, ?, ?, ?)",
            (unit_id, number, data["unit"], data["title"], data.get("note")),
        )
        for lpos, lesson in enumerate(data["lessons"]):
            try:
                conn.execute(
                    "INSERT INTO lessons (id, unit_id, position, title) VALUES (?, ?, ?, ?)",
                    (lesson["id"], unit_id, lpos, lesson["title"]),
                )
            except sqlite3.IntegrityError as e:
                raise ContentError(f"{source}: lesson id {lesson['id']!r} already used by another unit") from e
            for spos, sec in enumerate(lesson["sections"]):
                content = {k: v for k, v in sec.items() if k not in ("type", "title")}
                conn.execute(
                    "INSERT INTO sections (lesson_id, position, type, title, content) VALUES (?, ?, ?, ?, ?)",
                    (lesson["id"], spos, sec["type"], sec["title"], json.dumps(content, ensure_ascii=False)),
                )
        for kind, extra in (data.get("functions_and_writing") or {}).items():
            content = {k: v for k, v in extra.items() if k != "title"}
            conn.execute(
                "INSERT INTO unit_extras (unit_id, kind, title, content) VALUES (?, ?, ?, ?)",
                (unit_id, kind, extra["title"], json.dumps(content, ensure_ascii=False)),
            )
    return unit_id


def main(paths: list[str]) -> int:
    if not paths:
        paths = sorted(glob.glob(os.path.join(CONTENT_DIR, "unit*.json")))
        if not paths:
            print(f"No unit*.json files found in {CONTENT_DIR}")
            return 1
    conn = connect()
    init_schema(conn)
    failed = 0
    for path in paths:
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            unit_id = import_unit(conn, data, path)
            n_lessons = conn.execute("SELECT COUNT(*) FROM lessons WHERE unit_id = ?", (unit_id,)).fetchone()[0]
            n_sections = conn.execute(
                "SELECT COUNT(*) FROM sections s JOIN lessons l ON l.id = s.lesson_id WHERE l.unit_id = ?", (unit_id,)
            ).fetchone()[0]
            print(f"OK   {path} -> {unit_id}: {n_lessons} lesson(s), {n_sections} section(s)")
        except (OSError, json.JSONDecodeError, ContentError) as e:
            failed += 1
            print(f"FAIL {path}: {e}")
    conn.close()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
