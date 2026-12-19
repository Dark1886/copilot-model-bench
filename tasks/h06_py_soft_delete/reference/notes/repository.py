import sqlite3

from .errors import DuplicateTitle
from .models import Note

_COLUMNS = "id, user_id, title, body, created_at, deleted_at"


def _note(row):
    return Note(row["id"], row["user_id"], row["title"], row["body"], row["created_at"], row["deleted_at"])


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

    def get(self, user_id, note_id, include_deleted=False):
        sql = "SELECT %s FROM notes WHERE id = ? AND user_id = ?" % _COLUMNS
        if not include_deleted:
            sql += " AND deleted_at IS NULL"
        row = self.conn.execute(sql, (note_id, user_id)).fetchone()
        return _note(row) if row else None

    def list(self, user_id):
        rows = self.conn.execute(
            "SELECT %s FROM notes WHERE user_id = ? AND deleted_at IS NULL ORDER BY title" % _COLUMNS,
            (user_id,)).fetchall()
        return [_note(r) for r in rows]

    def search(self, user_id, text):
        like = "%" + text + "%"
        rows = self.conn.execute(
            "SELECT %s FROM notes WHERE user_id = ? AND deleted_at IS NULL AND (title LIKE ? OR body LIKE ?) "
            "ORDER BY title" % _COLUMNS, (user_id, like, like)).fetchall()
        return [_note(r) for r in rows]

    def list_deleted(self, user_id):
        rows = self.conn.execute(
            "SELECT %s FROM notes WHERE user_id = ? AND deleted_at IS NOT NULL ORDER BY deleted_at DESC, id DESC"
            % _COLUMNS, (user_id,)).fetchall()
        return [_note(r) for r in rows]

    def soft_delete(self, user_id, note_id, deleted_at):
        cur = self.conn.execute(
            "UPDATE notes SET deleted_at = ? WHERE id = ? AND user_id = ? AND deleted_at IS NULL",
            (deleted_at, note_id, user_id))
        self.conn.commit()
        return cur.rowcount > 0

    def restore(self, user_id, note_id):
        try:
            cur = self.conn.execute(
                "UPDATE notes SET deleted_at = NULL WHERE id = ? AND user_id = ? AND deleted_at IS NOT NULL",
                (note_id, user_id))
        except sqlite3.IntegrityError:
            self.conn.rollback()
            raise DuplicateTitle(note_id)
        self.conn.commit()
        return cur.rowcount > 0

    def purge_deleted_before(self, cutoff):
        cur = self.conn.execute("DELETE FROM notes WHERE deleted_at IS NOT NULL AND deleted_at < ?", (cutoff,))
        self.conn.commit()
        return cur.rowcount

    def delete(self, user_id, note_id):
        return self.soft_delete(user_id, note_id, None)
