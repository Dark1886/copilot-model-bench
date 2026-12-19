# Feature: Trash (soft delete, restore, purge)

Users keep deleting notes by accident. Deleting should move a note to the trash instead.

## Behaviour

1. `DELETE` (`delete_note_handler`) no longer removes the row. It sets `deleted_at` to the
   current time (ISO 8601, from the service clock) and returns 204. Deleting a note that
   doesn't exist, belongs to someone else, or is already in the trash returns 404.
2. Notes in the trash are invisible to the normal endpoints: `get_note_handler` returns 404,
   and they don't appear in `list_notes_handler`, with or without a search query.
3. New endpoint `list_deleted_handler(service, user_id)` returns `200, {"notes": [...]}`
   with the user's trashed notes, most recently deleted first.
4. New endpoint `restore_note_handler(service, user_id, note_id)` takes a note out of the
   trash and returns `200` with the note JSON. It returns 404 if the note doesn't exist or
   belongs to someone else, and 409 if the note isn't in the trash or if the user already
   has an active note with the same title.
5. Titles stay unique per user, but only among notes that aren't in the trash: creating
   a note with the same title as a trashed note is allowed.
6. New `NoteService.purge_deleted(older_than_days=30)` permanently deletes notes that have
   been in the trash for more than `older_than_days` days (by the service clock), for all
   users, and returns how many it removed.
7. Note JSON (`Note.to_json()`) gains a `"deleted_at"` field: `null` for active notes, the
   timestamp string for trashed ones.

## Database

Production databases are at schema version 2 and hold real data. Add a new migration;
don't edit migrations 1 and 2. Upgrading an existing version-2 database must keep every
note, with `deleted_at` empty.
