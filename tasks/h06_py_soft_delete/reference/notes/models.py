from dataclasses import dataclass
from typing import Optional


@dataclass
class Note:
    id: int
    user_id: str
    title: str
    body: str
    created_at: str
    deleted_at: Optional[str] = None

    def to_json(self):
        return {"id": self.id, "title": self.title, "body": self.body,
                "created_at": self.created_at, "deleted_at": self.deleted_at}
