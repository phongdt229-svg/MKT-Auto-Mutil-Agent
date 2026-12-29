"""SQLite: một file trong thư mục data/."""
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, expires TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, role TEXT, text TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS schedules(
  id INTEGER PRIMARY KEY, topic TEXT, topics TEXT DEFAULT '[]', channels TEXT, video INTEGER DEFAULT 0,
  time TEXT, end_date TEXT, active INTEGER DEFAULT 1, last_run_date TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY, request TEXT, topic TEXT, channels TEXT, video INTEGER DEFAULT 0,
  status TEXT DEFAULT 'queued', data TEXT DEFAULT '{}', error TEXT, publish_at TEXT, resume_at TEXT,
  schedule_id INTEGER, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS steps(
  id INTEGER PRIMARY KEY, job_id INTEGER, dept TEXT, agent TEXT, status TEXT, detail TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS publications(
  id INTEGER PRIMARY KEY, job_id INTEGER, channel TEXT, status TEXT, url TEXT, remote_id TEXT,
  error TEXT, stats TEXT, at TEXT, UNIQUE(job_id, channel));
CREATE TABLE IF NOT EXISTS costs(
  id INTEGER PRIMARY KEY, job_id INTEGER, provider TEXT, usd REAL, detail TEXT, at TEXT);
"""


def now():
    return datetime.now().replace(microsecond=0).isoformat(sep=" ")


def data_dir():
    path = Path(os.environ.get("VPA_DATA") or ROOT / "data")
    path.mkdir(parents=True, exist_ok=True)
    return path


def connect():
    con = sqlite3.connect(data_dir() / "app.db", timeout=30)
    con.row_factory = sqlite3.Row
    return con


def init():
    with closing(connect()) as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(SCHEMA)
        con.commit()


def query(sql, *args):
    with closing(connect()) as con:
        return [dict(r) for r in con.execute(sql, args)]


def one(sql, *args):
    rows = query(sql, *args)
    return rows[0] if rows else None


def execute(sql, *args):
    """Chạy lệnh ghi, trả về (lastrowid, rowcount)."""
    with closing(connect()) as con:
        cur = con.execute(sql, args)
        con.commit()
        return cur.lastrowid, cur.rowcount


def insert(table, **fields):
    cols = ",".join(fields)
    marks = ",".join("?" * len(fields))
    return execute(f"INSERT INTO {table}({cols}) VALUES({marks})", *fields.values())[0]


def update(table, row_id, **fields):
    sets = ",".join(f"{k}=?" for k in fields)
    execute(f"UPDATE {table} SET {sets} WHERE id=?", *fields.values(), row_id)


def get_setting(key, default=None):
    row = one("SELECT value FROM settings WHERE key=?", key)
    return json.loads(row["value"]) if row else default


def set_setting(key, value):
    execute("INSERT INTO settings(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            key, json.dumps(value, ensure_ascii=False))


def say(text, role="ai"):
    insert("messages", role=role, text=text, at=now())
