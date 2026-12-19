"""HTTP handlers (routing/framework glue stripped). Each returns (status, json_body)."""
from .errors import DuplicateTitle, NotFound, ValidationError


def create_note_handler(service, user_id, body):
    try:
        note = service.create(user_id, body.get("title"), body.get("body", ""))
    except ValidationError as e:
        return 400, {"error": str(e)}
    except DuplicateTitle:
        return 409, {"error": "a note with this title already exists"}
    return 201, note.to_json()


def get_note_handler(service, user_id, note_id):
    try:
        return 200, service.get(user_id, note_id).to_json()
    except NotFound:
        return 404, {"error": "not found"}


def list_notes_handler(service, user_id, query):
    notes = service.list(user_id, (query or {}).get("q"))
    return 200, {"notes": [n.to_json() for n in notes]}


def delete_note_handler(service, user_id, note_id):
    try:
        service.delete(user_id, note_id)
    except NotFound:
        return 404, {"error": "not found"}
    return 204, None


def list_deleted_handler(service, user_id):
    return 200, {"notes": [n.to_json() for n in service.list_deleted(user_id)]}


def restore_note_handler(service, user_id, note_id):
    from .service import NotInTrash
    try:
        return 200, service.restore(user_id, note_id).to_json()
    except NotFound:
        return 404, {"error": "not found"}
    except (NotInTrash, DuplicateTitle):
        return 409, {"error": "note is not in the trash or its title is taken"}
