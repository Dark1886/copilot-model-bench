import gc
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from notes import api, migrations
from notes.app import build
from notes.clock import FakeClock

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)

V1_SQL = """
    CREATE TABLE notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        title TEXT NOT NULL,
        body TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    );
    CREATE INDEX notes_user ON notes(user_id);
"""
V2_SQL = "CREATE UNIQUE INDEX notes_user_title ON notes(user_id, title);"


def norm(sql):
    return " ".join(sql.split())


class HiddenTrashTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(T0)
        self.svc = build(clock=self.clock)

    def make(self, title, user="u1", body=""):
        status, note = api.create_note_handler(self.svc, user, {"title": title, "body": body})
        self.assertEqual(status, 201)
        return note["id"]

    def titles(self, user="u1", q=None):
        return [n["title"] for n in api.list_notes_handler(self.svc, user, {"q": q} if q else {})[1]["notes"]]

    def test_delete_hides_from_get(self):
        nid = self.make("A")
        self.assertEqual(api.delete_note_handler(self.svc, "u1", nid)[0], 204)
        self.assertEqual(api.get_note_handler(self.svc, "u1", nid)[0], 404)

    def test_delete_hides_from_list_and_search(self):
        self.make("Alpha", body="shared word")
        nid = self.make("Beta", body="shared word")
        api.delete_note_handler(self.svc, "u1", nid)
        self.assertEqual(self.titles(), ["Alpha"])
        self.assertEqual(self.titles(q="shared"), ["Alpha"])
        self.assertEqual(self.titles(q="Beta"), [])

    def test_delete_twice_or_foreign_is_404(self):
        nid = self.make("A")
        api.delete_note_handler(self.svc, "u1", nid)
        self.assertEqual(api.delete_note_handler(self.svc, "u1", nid)[0], 404)
        other = self.make("B", user="u2")
        self.assertEqual(api.delete_note_handler(self.svc, "u1", other)[0], 404)
        self.assertEqual(api.get_note_handler(self.svc, "u2", other)[0], 200)
        self.assertEqual(api.delete_note_handler(self.svc, "u1", 99999)[0], 404)

    def test_row_is_kept_with_timestamp(self):
        nid = self.make("A")
        self.clock.advance(timedelta(hours=2))
        api.delete_note_handler(self.svc, "u1", nid)
        status, body = api.list_deleted_handler(self.svc, "u1")
        self.assertEqual(status, 200)
        self.assertEqual([n["id"] for n in body["notes"]], [nid])
        self.assertEqual(body["notes"][0]["deleted_at"], (T0 + timedelta(hours=2)).isoformat())

    def test_trash_order_and_isolation(self):
        a, b, c = self.make("A"), self.make("B"), self.make("C")
        self.make("Z", user="u2")
        for nid in (b, a, c):
            api.delete_note_handler(self.svc, "u1", nid)
            self.clock.advance(timedelta(minutes=5))
        api.delete_note_handler(self.svc, "u2", self.titles_ids("u2")[0])
        notes = api.list_deleted_handler(self.svc, "u1")[1]["notes"]
        self.assertEqual([n["title"] for n in notes], ["C", "A", "B"])

    def titles_ids(self, user):
        return [n["id"] for n in api.list_notes_handler(self.svc, user, {})[1]["notes"]]

    def test_active_json_has_null_deleted_at(self):
        nid = self.make("A")
        body = api.get_note_handler(self.svc, "u1", nid)[1]
        self.assertIn("deleted_at", body)
        self.assertIsNone(body["deleted_at"])

    def test_restore(self):
        nid = self.make("A")
        api.delete_note_handler(self.svc, "u1", nid)
        status, body = api.restore_note_handler(self.svc, "u1", nid)
        self.assertEqual(status, 200)
        self.assertIsNone(body["deleted_at"])
        self.assertEqual(api.get_note_handler(self.svc, "u1", nid)[0], 200)
        self.assertEqual(api.list_deleted_handler(self.svc, "u1")[1]["notes"], [])

    def test_restore_error_codes(self):
        nid = self.make("A")
        self.assertEqual(api.restore_note_handler(self.svc, "u1", nid)[0], 409)      # not in trash
        self.assertEqual(api.restore_note_handler(self.svc, "u1", 99999)[0], 404)    # missing
        api.delete_note_handler(self.svc, "u1", nid)
        self.assertEqual(api.restore_note_handler(self.svc, "u2", nid)[0], 404)      # someone else's

    def test_same_title_as_trashed_note_allowed(self):
        nid = self.make("Groceries")
        api.delete_note_handler(self.svc, "u1", nid)
        self.assertEqual(api.create_note_handler(self.svc, "u1", {"title": "Groceries"})[0], 201)

    def test_active_titles_still_unique(self):
        self.make("Groceries")
        self.assertEqual(api.create_note_handler(self.svc, "u1", {"title": "Groceries"})[0], 409)
        self.assertEqual(api.create_note_handler(self.svc, "u2", {"title": "Groceries"})[0], 201)

    def test_restore_conflicting_title_is_409(self):
        old = self.make("Groceries")
        api.delete_note_handler(self.svc, "u1", old)
        self.make("Groceries")
        self.assertEqual(api.restore_note_handler(self.svc, "u1", old)[0], 409)
        self.assertEqual(len(api.list_deleted_handler(self.svc, "u1")[1]["notes"]), 1)
        self.assertEqual(self.titles(), ["Groceries"])

    def test_purge(self):
        old, recent, active = self.make("Old"), self.make("Recent"), self.make("Active")
        other = self.make("Other", user="u2")
        api.delete_note_handler(self.svc, "u1", old)
        api.delete_note_handler(self.svc, "u2", other)
        self.clock.advance(timedelta(days=2))
        api.delete_note_handler(self.svc, "u1", recent)
        self.clock.advance(timedelta(days=29))       # old: 31 days in trash, recent: 29
        self.assertEqual(self.svc.purge_deleted(older_than_days=30), 2)
        self.assertEqual([n["id"] for n in api.list_deleted_handler(self.svc, "u1")[1]["notes"]], [recent])
        self.assertEqual(api.list_deleted_handler(self.svc, "u2")[1]["notes"], [])
        self.assertEqual(self.titles(), ["Active"])
        self.assertEqual(self.svc.purge_deleted(), 0)

    def test_upgrade_existing_v2_database(self):
        # A temp folder, not just a temp file: on Windows an open SQLite connection
        # locks the file, so os.remove() fails with WinError 32 (file in use).
        tmpdir = tempfile.mkdtemp()
        path = os.path.join(tmpdir, "notes.db")
        svc = check = None
        try:
            raw = sqlite3.connect(path)
            raw.executescript(V1_SQL)
            raw.executescript(V2_SQL)
            raw.execute("PRAGMA user_version = 2")
            raw.executemany("INSERT INTO notes (user_id, title, body, created_at) VALUES (?, ?, ?, ?)",
                            [("u1", "Keep me", "body1", "2025-01-01T00:00:00+00:00"),
                             ("u1", "Me too", "body2", "2025-01-02T00:00:00+00:00"),
                             ("u2", "Keep me", "body3", "2025-01-03T00:00:00+00:00")])
            raw.commit()
            raw.close()

            svc = build(path, clock=self.clock)
            self.assertEqual([n["title"] for n in api.list_notes_handler(svc, "u1", {})[1]["notes"]],
                             ["Keep me", "Me too"])
            first = api.list_notes_handler(svc, "u1", {})[1]["notes"][0]
            self.assertIsNone(first["deleted_at"])
            self.assertEqual(api.create_note_handler(svc, "u1", {"title": "Keep me"})[0], 409)
            api.delete_note_handler(svc, "u1", first["id"])
            self.assertEqual(api.create_note_handler(svc, "u1", {"title": "Keep me"})[0], 201)

            check = sqlite3.connect(path)
            self.assertGreaterEqual(check.execute("PRAGMA user_version").fetchone()[0], 3)
            self.assertEqual(check.execute("SELECT COUNT(*) FROM notes").fetchone()[0], 4)
        finally:
            if check is not None:
                check.close()
            # build() doesn't expose its connection, so drop the service and let
            # garbage collection close it before deleting the file.
            del svc
            gc.collect()
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_shipped_migrations_unchanged(self):
        self.assertEqual(migrations.MIGRATIONS[0][0], 1)
        self.assertEqual(norm(migrations.MIGRATIONS[0][1]), norm(V1_SQL))
        self.assertEqual(migrations.MIGRATIONS[1][0], 2)
        self.assertEqual(norm(migrations.MIGRATIONS[1][1]), norm(V2_SQL))

    def test_migrate_is_idempotent(self):
        conn = sqlite3.connect(":memory:")
        migrations.migrate(conn)
        v = migrations.current_version(conn)
        migrations.migrate(conn)
        self.assertEqual(migrations.current_version(conn), v)
        self.assertGreaterEqual(v, 3)
