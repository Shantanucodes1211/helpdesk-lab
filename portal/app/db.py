import sqlite3
import time

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
  description TEXT NOT NULL CHECK (length(description) BETWEEN 1 AND 4000),
  category TEXT NOT NULL CHECK (category IN ('Account','Access','Hardware','Software','Network','Security')),
  priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 4),
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','waiting','resolved')),
  requester TEXT NOT NULL,
  assignee TEXT,
  created_at INTEGER NOT NULL,
  due_at INTEGER NOT NULL,
  resolved_at INTEGER,
  resolution TEXT,
  scenario TEXT UNIQUE,
  CHECK ((status = 'resolved') = (resolved_at IS NOT NULL AND resolution IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS tickets_requester ON tickets(requester);
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY,
  ticket_id INTEGER NOT NULL REFERENCES tickets(id),
  author TEXT NOT NULL,
  body TEXT NOT NULL CHECK (length(body) BETWEEN 1 AND 4000),
  internal INTEGER NOT NULL DEFAULT 0 CHECK (internal IN (0,1)),
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS notes_ticket ON notes(ticket_id);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY,
  at INTEGER NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  target TEXT NOT NULL,
  ticket_id INTEGER REFERENCES tickets(id),
  outcome TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,
  username TEXT NOT NULL,
  purpose TEXT NOT NULL CHECK (purpose IN ('login','change_password')),
  csrf TEXT NOT NULL,
  is_tech INTEGER NOT NULL,
  role_checked_at INTEGER NOT NULL,
  created_at INTEGER NOT NULL,
  seen_at INTEGER NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def get_db():
    if "db" not in g:
        g.db = connect(current_app.config["DATABASE"])
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def audit(actor, action, target, outcome="done", ticket_id=None):
    db = get_db()
    db.execute(
        "INSERT INTO audit (at, actor, action, target, ticket_id, outcome) VALUES (?,?,?,?,?,?)",
        (int(time.time()), actor, action, target, ticket_id, outcome),
    )
    db.commit()
