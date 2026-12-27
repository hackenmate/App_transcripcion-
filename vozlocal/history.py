from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Entry:
    id: int
    created: str
    kind: str
    title: str
    body: str
    audio: str
    segments: str
    meta: str


class History:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS entries(
                id INTEGER PRIMARY KEY, created TEXT NOT NULL,
                kind TEXT NOT NULL CHECK(kind IN ('stt','tts')),
                title TEXT NOT NULL, body TEXT NOT NULL,
                audio TEXT NOT NULL DEFAULT '', segments TEXT NOT NULL DEFAULT '[]',
                meta TEXT NOT NULL DEFAULT '')""")

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def add(self, kind: str, title: str, body: str, audio: str = "", segments: str = "[]", meta: str = "") -> int:
        with closing(self.connect()) as db, db:
            cur = db.execute("INSERT INTO entries(created,kind,title,body,audio,segments,meta) VALUES(?,?,?,?,?,?,?)",
                             (datetime.now().astimezone().isoformat(timespec="seconds"), kind, title, body, audio, segments, meta))
            return int(cur.lastrowid)

    def list(self, query: str = "") -> list[Entry]:
        with closing(self.connect()) as db, db:
            pattern = "%" + query + "%"
            rows = db.execute("""SELECT id,created,kind,title,body,audio,segments,meta FROM entries
                                WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC""", (pattern, pattern)).fetchall()
            return [Entry(*row) for row in rows]

    def update_text(self, entry_id: int, body: str) -> None:
        with closing(self.connect()) as db, db:
            db.execute("UPDATE entries SET body=? WHERE id=?", (body, entry_id))

    def delete(self, entry_id: int) -> None:
        with closing(self.connect()) as db, db:
            db.execute("DELETE FROM entries WHERE id=?", (entry_id,))
