import json
import sqlite3

from .config import DB_PATH
from .models import Note


class NoteStore:
    """Keeps notes in a local SQLite file."""

    def __init__(self, path=DB_PATH):
        self.db = sqlite3.connect(path)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS notes ("
            "id INTEGER PRIMARY KEY, title TEXT, body TEXT, tags TEXT, updated REAL)"
        )

    def save(self, note):
        cur = self.db.execute(
            "INSERT INTO notes (title, body, tags, updated) VALUES (?, ?, ?, ?)",
            (note.title, note.body, json.dumps(note.tags), note.updated),
        )
        self.db.commit()
        note.id = cur.lastrowid
        return note

    def get(self, note_id):
        row = self.db.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        return self._note(row) if row else None

    def all(self):
        return [self._note(r) for r in self.db.execute("SELECT * FROM notes")]

    def changed_since(self, when):
        rows = self.db.execute("SELECT * FROM notes WHERE updated > ?", (when,))
        return [self._note(r) for r in rows]

    def _note(self, row):
        return Note(id=row[0], title=row[1], body=row[2], tags=json.loads(row[3]), updated=row[4])
