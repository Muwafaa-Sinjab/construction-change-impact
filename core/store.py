# Saves baselines and change requests in SQLite (as JSON text)
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime

from core.models import load_sample

DB_PATH = "data/app.db"


def _run(sql, params=()):
    # open the database, run one command, save, close
    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            cursor = conn.execute(sql, params)
            return cursor.fetchall(), cursor.lastrowid


def init_db(db_path="data/app.db", sample_path="data/sample_project.json") -> None:
    global DB_PATH
    DB_PATH = db_path
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    _run("CREATE TABLE IF NOT EXISTS baselines (version INTEGER PRIMARY KEY, "
         "created_at TEXT, snapshot TEXT, change_request_id TEXT)")
    _run("CREATE TABLE IF NOT EXISTS change_requests (id TEXT PRIMARY KEY, data TEXT)")
    if not list_baselines():
        save_baseline(load_sample(sample_path), None)  # version 1


def save_baseline(snapshot, change_request_id) -> int:
    # always adds a new row, old versions are never changed
    _, version = _run(
        "INSERT INTO baselines (created_at, snapshot, change_request_id) VALUES (?, ?, ?)",
        (datetime.now().isoformat(timespec="seconds"), json.dumps(snapshot), change_request_id))
    return version


def get_baseline(version: int):
    rows, _ = _run("SELECT version, created_at, snapshot, change_request_id "
                   "FROM baselines WHERE version = ?", (version,))
    if not rows:
        return None
    number, created_at, snapshot, cr_id = rows[0]
    return {"version": number, "created_at": created_at,
            "snapshot": json.loads(snapshot), "change_request_id": cr_id}


def get_latest_baseline():
    rows, _ = _run("SELECT MAX(version) FROM baselines")
    return get_baseline(rows[0][0])


def list_baselines():
    rows, _ = _run("SELECT version, created_at, change_request_id "
                   "FROM baselines ORDER BY version")
    return [{"version": v, "created_at": c, "change_request_id": r} for v, c, r in rows]


def save_change_request(cr: dict) -> None:
    # inserts a new request, or replaces the one with the same id
    _run("INSERT OR REPLACE INTO change_requests (id, data) VALUES (?, ?)",
         (cr["id"], json.dumps(cr)))


def get_change_request(cr_id):
    rows, _ = _run("SELECT data FROM change_requests WHERE id = ?", (cr_id,))
    return json.loads(rows[0][0]) if rows else None


def list_change_requests():
    rows, _ = _run("SELECT data FROM change_requests ORDER BY id")
    return [json.loads(row[0]) for row in rows]


def next_change_request_id() -> str:
    return f"CR-{len(list_change_requests()) + 1:03d}"