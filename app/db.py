"""Local-only storage. Public mode never saves personal data."""
import json
import sqlite3
from contextlib import closing
from . import config

PATH = config.BASE / "data" / "tailorbird.db"

def init() -> None:
    if config.MODE != "local":
        return
    PATH.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, resume TEXT, letter TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")

def load() -> dict:
    with closing(sqlite3.connect(PATH)) as con:
        row = con.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    return json.loads(row[0]) if row else {}

def save(data: dict) -> None:
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("INSERT OR REPLACE INTO profile (id, data) VALUES (1, ?)", (json.dumps(data),))

def history() -> list:
    with closing(sqlite3.connect(PATH)) as con:
        rows = con.execute("SELECT id, label, substr(created, 1, 10) FROM applications ORDER BY id DESC LIMIT 100").fetchall()
    return [{"id": r[0], "label": r[1], "created": r[2]} for r in rows]

def get_app(app_id: int):
    with closing(sqlite3.connect(PATH)) as con:
        row = con.execute("SELECT label, resume, letter FROM applications WHERE id = ?", (app_id,)).fetchone()
    return {"label": row[0], "resume": row[1], "letter": row[2]} if row else None

def add_app(label: str, resume: str, letter: str) -> None:
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("INSERT INTO applications (label, resume, letter) VALUES (?, ?, ?)", (label, resume, letter))

def del_app(app_id: int) -> None:
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("DELETE FROM applications WHERE id = ?", (app_id,))

def _label(d: dict) -> str:
    for text in (d.get("contact", ""), d.get("resume", "")):
        for line in text.splitlines():
            if line.strip():
                return line.strip().split("|")[0].strip()[:60].title()
    return "Untitled"

def people() -> list:
    with closing(sqlite3.connect(PATH)) as con:
        return [{"id": r[0], "name": r[1]} for r in con.execute("SELECT id, name FROM people ORDER BY name")]

def person(pid: int):
    with closing(sqlite3.connect(PATH)) as con:
        row = con.execute("SELECT data FROM people WHERE id = ?", (pid,)).fetchone()
    return json.loads(row[0]) if row else None

def save_person(pid, data: dict) -> dict:
    name = _label(data)
    with closing(sqlite3.connect(PATH)) as con, con:
        if pid and con.execute("SELECT 1 FROM people WHERE id = ?", (pid,)).fetchone():
            con.execute("UPDATE people SET name = ?, data = ? WHERE id = ?", (name, json.dumps(data), pid))
        else:
            pid = con.execute("INSERT INTO people (name, data) VALUES (?, ?)", (name, json.dumps(data))).lastrowid
    return {"id": pid, "name": name}

def del_person(pid: int) -> None:
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("DELETE FROM people WHERE id = ?", (pid,))

_first_init = init

def init() -> None:
    _first_init()
    if config.MODE != "local":
        return
    with closing(sqlite3.connect(PATH)) as con, con:
        con.execute("CREATE TABLE IF NOT EXISTS people (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, data TEXT NOT NULL)")
        if con.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0:
            row = con.execute("SELECT data FROM profile WHERE id = 1").fetchone()
            if row:
                data = json.loads(row[0])
                con.execute("INSERT INTO people (name, data) VALUES (?, ?)", (_label(data), row[0]))