"""Read-only API for course content (units, lessons, sections, extras)."""
import json

from fastapi import APIRouter, HTTPException

from content_db import open_db

router = APIRouter()


def _section(row) -> dict:
    # Rebuild the section exactly as in the source JSON: type, title, then its own fields.
    return {"type": row["type"], "title": row["title"], **json.loads(row["content"])}


def _unit_or_404(conn, unit_id: str):
    unit = conn.execute("SELECT * FROM units WHERE id = ?", (unit_id,)).fetchone()
    if unit is None:
        raise HTTPException(status_code=404, detail=f"Unit {unit_id!r} not found")
    return unit


@router.get("/health")
def health():
    try:
        with open_db() as conn:
            units = conn.execute("SELECT COUNT(*) FROM units").fetchone()[0]
    except Exception:
        raise HTTPException(status_code=503, detail="database unavailable or not imported yet")
    return {"status": "ok", "units": units}


@router.get("/units")
def list_units():
    with open_db() as conn:
        rows = conn.execute(
            """SELECT u.id, u.label, u.title, u.note, COUNT(l.id) AS lesson_count
               FROM units u LEFT JOIN lessons l ON l.unit_id = u.id
               GROUP BY u.id ORDER BY u.number"""
        ).fetchall()
    return [
        {"id": r["id"], "unit": r["label"], "title": r["title"], "note": r["note"], "lesson_count": r["lesson_count"]}
        for r in rows
    ]


@router.get("/units/{unit_id}/lessons")
def list_lessons(unit_id: str):
    with open_db() as conn:
        _unit_or_404(conn, unit_id)
        rows = conn.execute(
            """SELECT l.id, l.title, COUNT(s.id) AS section_count
               FROM lessons l LEFT JOIN sections s ON s.lesson_id = l.id
               WHERE l.unit_id = ? GROUP BY l.id ORDER BY l.position""",
            (unit_id,),
        ).fetchall()
    return [{"id": r["id"], "title": r["title"], "section_count": r["section_count"]} for r in rows]


@router.get("/lessons/{lesson_id}")
def get_lesson(lesson_id: str):
    with open_db() as conn:
        lesson = conn.execute("SELECT id, unit_id, title FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
        if lesson is None:
            raise HTTPException(status_code=404, detail=f"Lesson {lesson_id!r} not found")
        sections = conn.execute(
            "SELECT type, title, content FROM sections WHERE lesson_id = ? ORDER BY position", (lesson_id,)
        ).fetchall()
    return {
        "id": lesson["id"],
        "unit_id": lesson["unit_id"],
        "title": lesson["title"],
        "sections": [_section(s) for s in sections],
    }


@router.get("/units/{unit_id}/extras")
def get_extras(unit_id: str):
    with open_db() as conn:
        _unit_or_404(conn, unit_id)
        rows = conn.execute("SELECT kind, title, content FROM unit_extras WHERE unit_id = ?", (unit_id,)).fetchall()
    return {r["kind"]: {"title": r["title"], **json.loads(r["content"])} for r in rows}
