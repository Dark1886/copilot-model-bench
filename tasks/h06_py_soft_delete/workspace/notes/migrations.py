"""Schema migrations. PRAGMA user_version stores the current version.

Migrations that have shipped are already applied in production: never edit them,
add a new one instead.
"""

MIGRATIONS = [
    (1, """
        CREATE TABLE notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
        CREATE INDEX notes_user ON notes(user_id);
    """),
    (2, """
        CREATE UNIQUE INDEX notes_user_title ON notes(user_id, title);
    """),
]


def current_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def migrate(conn):
    """Apply every migration newer than the database's version."""
    version = current_version(conn)
    for number, sql in MIGRATIONS:
        if number > version:
            conn.executescript(sql)
            conn.execute("PRAGMA user_version = %d" % number)
    conn.commit()
