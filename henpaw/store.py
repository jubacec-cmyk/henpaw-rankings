"""SQLite storage for runs. Every run ever seen is kept."""
import json
import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    run_key TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    season INTEGER NOT NULL,
    period INTEGER NOT NULL,
    dungeon_id INTEGER NOT NULL,
    level INTEGER NOT NULL,
    duration_ms INTEGER NOT NULL,
    completed_ms INTEGER NOT NULL,
    timed INTEGER NOT NULL,
    members TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS runs_by_dungeon ON runs (region, season, dungeon_id);
CREATE TABLE IF NOT EXISTS dungeons (
    dungeon_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    timer_ms INTEGER
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def connect(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    return db


def save_runs(db, runs):
    db.executemany(
        "INSERT OR IGNORE INTO runs VALUES (?,?,?,?,?,?,?,?,?,?)",
        [
            (
                r["run_key"], r["region"], r["season"], r["period"],
                r["dungeon_id"], r["level"], r["duration_ms"],
                r["completed_ms"], int(r["timed"]), json.dumps(r["members"]),
            )
            for r in runs
        ],
    )
    db.commit()


def load_runs(db, region, season, dungeon_id):
    rows = db.execute(
        "SELECT run_key, period, level, duration_ms, completed_ms, timed, members"
        " FROM runs WHERE region=? AND season=? AND dungeon_id=?",
        (region, season, dungeon_id),
    )
    return [
        {
            "run_key": k, "period": p, "level": lv, "duration_ms": d,
            "completed_ms": c, "timed": bool(t), "members": json.loads(m),
        }
        for k, p, lv, d, c, t, m in rows
    ]


def set_meta(db, key, value):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, json.dumps(value)))
    db.commit()


def get_meta(db, key, default=None):
    row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default
