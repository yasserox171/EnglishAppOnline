import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import sqlite3

from content_api import router as content_router
from content_db import DB_PATH, connect, init_schema

app = FastAPI(title="Bac2 English API")
app.include_router(content_router)

# Lesson videos (mp4) served from the videos/ folder, e.g. /videos/u1-l1-gerund.mp4
VIDEO_DIR = os.environ.get("VIDEO_DIR", "videos")
os.makedirs(VIDEO_DIR, exist_ok=True)
app.mount("/videos", StaticFiles(directory=VIDEO_DIR), name="videos")

# Make sure the content tables exist even before the first import.
with connect() as _conn:
    init_schema(_conn)
_conn.close()

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT)")
db.commit()

class Note(BaseModel):
    text: str

@app.get("/notes")
def list_notes():
    rows = db.execute("SELECT id, text FROM notes").fetchall()
    return [{"id": r[0], "text": r[1]} for r in rows]

@app.post("/notes")
def add_note(note: Note):
    cur = db.execute("INSERT INTO notes (text) VALUES (?)", (note.text,))
    db.commit()
    return {"id": cur.lastrowid, "text": note.text}
