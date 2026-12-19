from .clock import Clock
from .db import connect
from .migrations import migrate
from .repository import NoteRepository
from .service import NoteService


def build(db_path=":memory:", clock=None):
    conn = connect(db_path)
    migrate(conn)
    return NoteService(NoteRepository(conn), clock or Clock())
