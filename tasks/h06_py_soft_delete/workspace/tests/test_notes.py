import unittest
from datetime import datetime, timezone

from notes import api
from notes.app import build
from notes.clock import FakeClock


class NotesApiTests(unittest.TestCase):
    def setUp(self):
        self.svc = build(clock=FakeClock(datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)))

    def test_create_and_get(self):
        status, note = api.create_note_handler(self.svc, "u1", {"title": "Groceries", "body": "milk"})
        self.assertEqual(status, 201)
        self.assertEqual(api.get_note_handler(self.svc, "u1", note["id"])[1]["body"], "milk")

    def test_duplicate_title(self):
        api.create_note_handler(self.svc, "u1", {"title": "A"})
        self.assertEqual(api.create_note_handler(self.svc, "u1", {"title": "A"})[0], 409)

    def test_delete(self):
        _, note = api.create_note_handler(self.svc, "u1", {"title": "A"})
        self.assertEqual(api.delete_note_handler(self.svc, "u1", note["id"])[0], 204)
        self.assertEqual(api.get_note_handler(self.svc, "u1", note["id"])[0], 404)


if __name__ == "__main__":
    unittest.main()
