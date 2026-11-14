import json
import sqlite3
import time
from pathlib import Path


OPEN_STATES = ("queued", "creating", "assigned", "ready", "drafted", "sending")
FIELDS = {
    "phase", "issue_id", "draft", "handoff", "draft_id", "outbound_id",
    "send_started", "assigned_at", "attempts", "retry_at", "delivery",
}


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
            PRAGMA journal_mode = WAL;
            PRAGMA synchronous = FULL;
            CREATE TABLE IF NOT EXISTS requests (
                id TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL,
                reference TEXT NOT NULL UNIQUE,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                phase TEXT NOT NULL,
                received_at TEXT NOT NULL,
                issue_id TEXT,
                draft TEXT,
                handoff TEXT,
                draft_id TEXT,
                outbound_id TEXT,
                send_started REAL,
                assigned_at REAL,
                delivery TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                retry_at REAL NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS requests_phase ON requests (phase, received_at, id);
            CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY,
                request_id TEXT NOT NULL,
                time REAL NOT NULL,
                action TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            INSERT OR IGNORE INTO settings VALUES ('paused', '1');
        """)

    def value(self, key):
        result = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return result["value"] if result else None

    def setting(self, key, value):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(value)))

    def contains(self, message_id):
        return self.db.execute("SELECT 1 FROM requests WHERE id=?", (message_id,)).fetchone() is not None

    def add(self, item, action):
        with self.db:
            result = self.db.execute("""
                INSERT OR IGNORE INTO requests (id, thread_id, reference, subject, body, phase, received_at)
                VALUES (:id, :thread_id, :reference, :subject, :body, :phase, :received_at)
            """, item)
            if result.rowcount:
                self.event(item["id"], action)

    def event(self, message_id, action):
        self.db.execute("INSERT INTO events (request_id, time, action) VALUES (?, ?, ?)",
                        (message_id, time.time(), action))

    def update(self, message_id, action, **values):
        if not values or not values.keys() <= FIELDS:
            raise ValueError("Unexpected request fields")
        assignments = ", ".join(f"{field}=?" for field in values)
        with self.db:
            self.db.execute(f"UPDATE requests SET {assignments} WHERE id=?",
                            (*values.values(), message_id))
            self.event(message_id, action)

    def request(self, message_id):
        return self.db.execute("SELECT * FROM requests WHERE id=?", (message_id,)).fetchone()

    def next_request(self):
        placeholders = ",".join("?" for _ in OPEN_STATES)
        return self.db.execute(f"""
            SELECT * FROM requests WHERE phase IN ({placeholders})
            ORDER BY phase = 'queued', received_at, id LIMIT 1
        """, OPEN_STATES).fetchone()

    def deliveries(self, now):
        return self.db.execute("""
            SELECT * FROM requests WHERE phase='submitted' AND retry_at <= ?
            ORDER BY retry_at, id LIMIT 5
        """, (now,)).fetchall()

    def summary(self):
        return [
            dict(row) for row in self.db.execute("""
                SELECT id, issue_id, phase, delivery, outbound_id, attempts, retry_at
                FROM requests ORDER BY received_at DESC LIMIT 50
            """)
        ]

    def export(self):
        with self.db:
            self.db.execute("BEGIN")
            return {
                "requests": [dict(row) for row in self.db.execute("SELECT * FROM requests")],
                "events": [dict(row) for row in self.db.execute("SELECT * FROM events ORDER BY sequence")],
            }

    def snapshot(self, target):
        with sqlite3.connect(target) as destination:
            self.db.backup(destination)
            destination.execute("PRAGMA journal_mode=DELETE")

    def print_summary(self):
        print(json.dumps({"paused": self.value("paused") == "1", "requests": self.summary()}, indent=2))
