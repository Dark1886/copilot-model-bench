from .errors import NotFound, ValidationError

MAX_TITLE = 200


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
        if not self.repo.delete(user_id, note_id):
            raise NotFound(note_id)
