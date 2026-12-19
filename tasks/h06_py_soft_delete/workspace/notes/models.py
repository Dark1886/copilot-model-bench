from dataclasses import dataclass


@dataclass
class Note:
    id: int
    user_id: str
    title: str
    body: str
    created_at: str

    def to_json(self):
        return {"id": self.id, "title": self.title, "body": self.body, "created_at": self.created_at}
