"""Helper de tracking — usar como context manager dentro do robô."""
from __future__ import annotations
import json
import sqlite3
import time
import uuid
from datetime import datetime
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "rpa.db"


class RpaRun:
    def __init__(self, bot: str, deal_id: str | None = None, metadata: dict | None = None):
        self.id = uuid.uuid4().hex
        self.bot = bot
        self.deal_id = deal_id
        self.metadata = metadata or {}
        self.current_step = ""
        self.started = None

    def step(self, name: str) -> None:
        self.current_step = name

    def __enter__(self):
        self.started = time.perf_counter()
        with sqlite3.connect(DB) as c:
            c.execute("""INSERT INTO rpa_runs (id, bot, status, started_at, deal_id, metadata)
                         VALUES (?, ?, 'running', ?, ?, ?)""",
                      (self.id, self.bot, datetime.utcnow().isoformat(), self.deal_id, json.dumps(self.metadata)))
        return self

    def __exit__(self, exc_type, exc, tb):
        dur = round(time.perf_counter() - self.started, 3)
        if exc:
            with sqlite3.connect(DB) as c:
                c.execute("""UPDATE rpa_runs SET status='fail', step_failed=?, error_type=?, error_msg=?,
                             finished_at=?, duration_s=? WHERE id=?""",
                          (self.current_step, type(exc).__name__, str(exc),
                           datetime.utcnow().isoformat(), dur, self.id))
        else:
            with sqlite3.connect(DB) as c:
                c.execute("""UPDATE rpa_runs SET status='ok', finished_at=?, duration_s=? WHERE id=?""",
                          (datetime.utcnow().isoformat(), dur, self.id))
        return False  # re-raise se houver
