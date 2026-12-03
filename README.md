# EnglishApp backend (test)

Install: pip install -r requirements.txt
Run:     uvicorn main:app --host 127.0.0.1 --port 8000
Docs:    http://127.0.0.1:8000/docs
Public:  cloudflared tunnel --url http://127.0.0.1:8000

## Course content (Bac2 English)
Import:  python import_content.py                 # all bac2-app-v58/data/unit*.json
         python import_content.py path/unit2.json # specific files (safe to re-run)
Env:     DB_PATH (default test.db), CONTENT_DIR (default bac2-app-v58/data)
API:     GET /health, /units, /units/{unit_id}/lessons, /units/{unit_id}/extras, /lessons/{lesson_id}
