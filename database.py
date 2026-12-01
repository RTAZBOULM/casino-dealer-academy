"""Sauvegarde locale (SQLite) : essais, réglages et règles.

Une seule classe, `Database`, utilisée par toute l'application. Les tables
sont créées automatiquement au premier lancement.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS attempts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT    NOT NULL,
    module      TEXT    NOT NULL,
    exercise    TEXT    NOT NULL DEFAULT '',
    level       INTEGER NOT NULL DEFAULT 1,
    duration    REAL    NOT NULL DEFAULT 0,
    correct     INTEGER NOT NULL DEFAULT 0,
    errors      INTEGER NOT NULL DEFAULT 0,
    success     INTEGER NOT NULL DEFAULT 0,
    xp          INTEGER NOT NULL DEFAULT 0,
    details     TEXT    NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_attempts_module ON attempts(module, exercise);
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Database:
    """Accès simple à la base SQLite de l'application."""

    def __init__(self, path: Path | str = config.DB_PATH):
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ------------------------------------------------------------------ essais
    def add_attempt(self, module: str, exercise: str = "", level: int = 1,
                    duration: float = 0.0, correct: int = 0, errors: int = 0,
                    success: bool = False, xp: int = 0,
                    details: dict | None = None,
                    created_at: str | None = None) -> int:
        cur = self.conn.execute(
            "INSERT INTO attempts(created_at, module, exercise, level, duration,"
            " correct, errors, success, xp, details) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (created_at or datetime.now().isoformat(timespec="seconds"), module,
             exercise, int(level), float(duration), int(correct), int(errors),
             int(bool(success)), int(xp), json.dumps(details or {}, ensure_ascii=False)),
        )
        self.conn.commit()
        return cur.lastrowid

    def attempts(self, module: str | None = None, exercise: str | None = None,
                 limit: int | None = None, newest_first: bool = True) -> list[dict]:
        sql = "SELECT * FROM attempts"
        cond, args = [], []
        if module:
            cond.append("module = ?")
            args.append(module)
        if exercise:
            cond.append("exercise = ?")
            args.append(exercise)
        if cond:
            sql += " WHERE " + " AND ".join(cond)
        sql += " ORDER BY id " + ("DESC" if newest_first else "ASC")
        if limit:
            sql += f" LIMIT {int(limit)}"
        rows = []
        for r in self.conn.execute(sql, args):
            d = dict(r)
            d["details"] = json.loads(d["details"] or "{}")
            d["success"] = bool(d["success"])
            rows.append(d)
        return rows

    def total_xp(self) -> int:
        row = self.conn.execute("SELECT COALESCE(SUM(xp),0) FROM attempts").fetchone()
        return int(row[0])

    def summary(self) -> dict:
        """Chiffres affichés dans le menu principal."""
        row = self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(success),0), COALESCE(SUM(correct),0),"
            " COALESCE(SUM(errors),0) FROM attempts").fetchone()
        count, successes, correct, errors = (int(x) for x in row)
        answers = correct + errors
        best = self.conn.execute(
            "SELECT MIN(duration) FROM attempts WHERE module='cards' AND success=1"
            " AND exercise='ex3'").fetchone()[0]
        if best is None:
            best = self.conn.execute(
                "SELECT MIN(duration) FROM attempts WHERE module='cards' AND success=1"
            ).fetchone()[0]
        return {
            "attempts": count,
            "successes": successes,
            "rate": (correct / answers * 100) if answers else 0.0,
            "best_time": best,
            "xp": self.total_xp(),
        }

    def practice_days(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT substr(created_at,1,10) d FROM attempts ORDER BY d").fetchall()
        return [r[0] for r in rows]

    def reset(self) -> None:
        self.conn.execute("DELETE FROM attempts")
        self.conn.execute("DELETE FROM kv WHERE key='ranked'")
        self.conn.commit()

    # ------------------------------------------------------------- réglages
    def get(self, key: str, default=None):
        row = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        if row is None:
            return default
        return json.loads(row[0])

    def set(self, key: str, value) -> None:
        self.conn.execute("INSERT OR REPLACE INTO kv(key, value) VALUES (?,?)",
                          (key, json.dumps(value, ensure_ascii=False)))
        self.conn.commit()

    def rules(self) -> dict:
        rules = dict(config.DEFAULT_RULES)
        rules.update(self.get("rules", {}) or {})
        return rules

    def settings(self) -> dict:
        s = dict(config.DEFAULT_SETTINGS)
        s.update(self.get("settings", {}) or {})
        return s

    def close(self) -> None:
        self.conn.close()
