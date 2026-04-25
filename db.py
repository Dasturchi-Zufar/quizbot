"""
SQLite async database — aiosqlite orqali
"""

import aiosqlite
import json
from datetime import datetime


class Database:
    def __init__(self, path: str = "quiz.db"):
        self.path = path
        self.db: aiosqlite.Connection = None

    async def init(self):
        self.db = await aiosqlite.connect(self.path)
        self.db.row_factory = aiosqlite.Row
        await self.db.execute("PRAGMA journal_mode=WAL")
        await self._create_tables()
        await self.db.commit()

    async def _create_tables(self):
        await self.db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY,
            name       TEXT,
            username   TEXT,
            joined_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS packs (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id        INTEGER,
            name           TEXT,
            questions_json TEXT,
            q_count        INTEGER,
            created_at     TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS results (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER,
            pack_id    INTEGER,
            topic      TEXT,
            total      INTEGER,
            correct    INTEGER,
            pct        REAL,
            played_at  TEXT DEFAULT (datetime('now')),
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(pack_id) REFERENCES packs(id)
        );
        """)

    # ── Users ────────────────────────────────────────────────────────────────

    async def upsert_user(self, user_id: int, name: str, username: str | None):
        await self.db.execute("""
            INSERT INTO users(id, name, username) VALUES(?,?,?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name, username=excluded.username
        """, (user_id, name, username))
        await self.db.commit()

    # ── Packs ────────────────────────────────────────────────────────────────

    async def save_pack(self, user_id: int, name: str, questions: list) -> int:
        cur = await self.db.execute("""
            INSERT INTO packs(user_id, name, questions_json, q_count)
            VALUES(?,?,?,?)
        """, (user_id, name, json.dumps(questions, ensure_ascii=False), len(questions)))
        await self.db.commit()
        return cur.lastrowid

    async def get_pack(self, pack_id: int) -> dict | None:
        cur = await self.db.execute("SELECT * FROM packs WHERE id=?", (pack_id,))
        row = await cur.fetchone()
        return dict(row) if row else None

    async def get_user_packs(self, user_id: int) -> list[dict]:
        cur = await self.db.execute(
            "SELECT id, name, q_count, created_at FROM packs WHERE user_id=? ORDER BY created_at DESC",
            (user_id,)
        )
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # ── Results ──────────────────────────────────────────────────────────────

    async def save_result(self, user_id: int, pack_id: int, topic: str,
                           total: int, correct: int, pct: float):
        await self.db.execute("""
            INSERT INTO results(user_id, pack_id, topic, total, correct, pct)
            VALUES(?,?,?,?,?,?)
        """, (user_id, pack_id, topic, total, correct, pct))
        await self.db.commit()

    async def get_user_stats(self, user_id: int) -> dict:
        cur = await self.db.execute("""
            SELECT
                COUNT(*)       AS total_sessions,
                COALESCE(AVG(pct), 0)   AS avg_pct,
                COALESCE(MAX(pct), 0)   AS best_pct,
                COALESCE(MIN(pct), 0)   AS worst_pct,
                COALESCE(SUM(correct), 0) AS total_correct,
                COALESCE(SUM(total), 0)   AS total_questions
            FROM results WHERE user_id=?
        """, (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else {
            "total_sessions": 0, "avg_pct": 0, "best_pct": 0,
            "worst_pct": 0, "total_correct": 0, "total_questions": 0
        }

    async def get_leaderboard(self, limit: int = 10) -> list[dict]:
        cur = await self.db.execute("""
            SELECT
                u.name,
                COUNT(r.id)    AS sessions,
                AVG(r.pct)     AS avg_pct,
                SUM(r.correct) AS total_correct
            FROM results r
            JOIN users u ON u.id = r.user_id
            GROUP BY r.user_id
            ORDER BY avg_pct DESC, sessions DESC
            LIMIT ?
        """, (limit,))
        rows = await cur.fetchall()
        return [dict(r) for r in rows]

    async def close(self):
        if self.db:
            await self.db.close()
