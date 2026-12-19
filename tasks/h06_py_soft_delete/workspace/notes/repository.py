import sqlite3

from .errors import DuplicateTitle
from .models import Note

_COLUMNS = "id, user_id, title, body, created_at"


def _note(row):
    return Note(row["id"], row["user_id"], row["title"], row["body"], row["created_at"])


class NoteRepository:
    def __init__(self, conn):
        self.conn = conn

    def create(self, user_id, title, body, created_at):
        try:
            cur = self.conn.execute(
                "INSERT INTO notes (user_id, title, body, created_at) VALUES (?, ?, ?, ?)",
                (user_id, title, body, created_at))
        except sqlite3.IntegrityError:
            raise DuplicateTitle(title)
        self.conn.commit()
        return cur.lastrowid

    def get(self, user_id, note_id):
        row = self.conn.execute(
            "SELECT %s FROM notes WHERE id = ? AND user_id = ?" % _COLUMNS, (note_id, user_id)).fetchone()
        return _note(row) if row else None

    def list(self, user_id):
        rows = self.conn.execute(
            "SELECT %s FROM notes WHERE user_id = ? ORDER BY title" % _COLUMNS, (user_id,)).fetchall()
        return [_note(r) for r in rows]

    def search(self, user_id, text):
        like = "%" + text + "%"
        rows = self.conn.execute(
            "SELECT %s FROM notes WHERE user_id = ? AND (title LIKE ? OR body LIKE ?) ORDER BY title" % _COLUMNS,
            (user_id, like, like)).fetchall()
        return [_note(r) for r in rows]

    def delete(self, user_id, note_id):
        cur = self.conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))
        self.conn.commit()
        return cur.rowcount > 0
