"""SQLite access and schema. The DB path is read on every call so tests can point at a temp file."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def db_path() -> str:
    default = Path(__file__).resolve().parent.parent / "data" / "app.db"
    return os.environ.get("DB_PATH", str(default))


@contextmanager
def get_conn():
    Path(db_path()).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS policies (
    policy_id      TEXT PRIMARY KEY,
    title          TEXT NOT NULL,
    body           TEXT NOT NULL,
    effective_date TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('current', 'expired'))
);

CREATE TABLE IF NOT EXISTS items (
    item_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    body       TEXT NOT NULL,
    category   TEXT NOT NULL,
    priority   TEXT NOT NULL CHECK (priority IN ('normal', 'urgent')),
    policy_id  TEXT NOT NULL REFERENCES policies(policy_id),
    status     TEXT NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'drafted', 'approved', 'edited', 'rejected'))
);

CREATE TABLE IF NOT EXISTS drafts (
    draft_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id           INTEGER NOT NULL REFERENCES items(item_id),
    version           INTEGER NOT NULL,
    answer            TEXT NOT NULL,
    cited_policy_id   TEXT NOT NULL,
    confidence        REAL NOT NULL,
    needs_escalation  INTEGER NOT NULL,
    warnings          TEXT NOT NULL DEFAULT '[]',
    model             TEXT NOT NULL,
    created_at        TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (item_id, version)
);

-- Append-only: every reviewer decision is a new row, history is never overwritten.
CREATE TABLE IF NOT EXISTS decisions (
    decision_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id       INTEGER NOT NULL REFERENCES items(item_id),
    draft_id      INTEGER NOT NULL REFERENCES drafts(draft_id),
    action        TEXT NOT NULL CHECK (action IN ('approve', 'edit', 'reject')),
    final_text    TEXT,
    reason        TEXT,
    reviewer      TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def init_db() -> None:
    from .seed import seed_if_empty

    with get_conn() as conn:
        conn.executescript(SCHEMA)
        seed_if_empty(conn)
