from datetime import timedelta

from .errors import DuplicateTitle, NotFound, ValidationError

MAX_TITLE = 200


class NotInTrash(Exception):
    pass


class NoteService:
    def __init__(self, repo, clock):
        self.repo = repo
        self.clock = clock

    def _now(self):
        return self.clock.now().isoformat()

    def create(self, user_id, title, body=""):
        title = (title or "").strip()
        if not title or len(title) > MAX_TITLE:
            raise ValidationError("title must be 1-%d characters" % MAX_TITLE)
        note_id = self.repo.create(user_id, title, body or "", self._now())
        return self.repo.get(user_id, note_id)

    def get(self, user_id, note_id):
        note = self.repo.get(user_id, note_id)
        if note is None:
            raise NotFound(note_id)
        return note

    def list(self, user_id, query=None):
        return self.repo.search(user_id, query) if query else self.repo.list(user_id)

    def delete(self, user_id, note_id):
        if not self.repo.soft_delete(user_id, note_id, self._now()):
            raise NotFound(note_id)

    def list_deleted(self, user_id):
        return self.repo.list_deleted(user_id)

    def restore(self, user_id, note_id):
        note = self.repo.get(user_id, note_id, include_deleted=True)
        if note is None:
            raise NotFound(note_id)
        if note.deleted_at is None:
            raise NotInTrash(note_id)
        self.repo.restore(user_id, note_id)  # may raise DuplicateTitle
        return self.repo.get(user_id, note_id)

    def purge_deleted(self, older_than_days=30):
        cutoff = (self.clock.now() - timedelta(days=older_than_days)).isoformat()
        return self.repo.purge_deleted_before(cutoff)


__all__ = ["NoteService", "NotInTrash", "DuplicateTitle"]
