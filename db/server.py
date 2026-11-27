"""Only this service opens the SQLite file. All SQL stays inside this process."""
import hmac
import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from wire import CHOICES, KEY, Handler, Problem, secret, serve

FILE = os.environ.get("DB_PATH", "/data/votes.sqlite3")
TOKEN = secret()


def connect():
    db = sqlite3.connect(FILE, timeout=3)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA synchronous=FULL")
    return db


def initialize():
    with closing(connect()) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS votes (
            id TEXT PRIMARY KEY, choice TEXT NOT NULL CHECK(choice IN ('same','changed','missing')),
            writer TEXT NOT NULL, slot TEXT NOT NULL, saved_at TEXT NOT NULL
        )""")


def save(db, vote):
    key, choice = vote.get("id"), vote.get("choice")
    if not isinstance(key, str) or not KEY.fullmatch(key) or choice not in CHOICES:
        raise Problem(400, "Érvénytelen szavazat.")
    writer, slot = vote.get("writer"), vote.get("slot")
    if not all(isinstance(item, str) and 0 < len(item) <= 128 for item in (writer, slot)):
        raise Problem(400, "Hiányzó replikazonosító.")
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    with db:
        inserted = db.execute("""INSERT INTO votes(id, choice, writer, slot, saved_at)
            VALUES (?, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING""", (key, choice, writer, slot, now))
        receipt = dict(db.execute("SELECT * FROM votes WHERE id=?", (key,)).fetchone())
        if receipt["choice"] != choice:
            raise Problem(409, "Ezzel az azonosítóval már másik válasz szerepel.")
    return (201 if inserted.rowcount == 1 else 200), receipt


class Store(Handler):
    def route(self):
        if self.path != "/health" and not hmac.compare_digest(
            self.headers.get("X-Store-Token", "").encode(), TOKEN.encode()
        ):
            raise Problem(403, "Belső végpont.")
        try:
            with closing(connect()) as db:
                if self.command == "GET":
                    if self.path == "/health":
                        db.execute("SELECT id FROM votes LIMIT 1").fetchone()
                        return 200, {"ok": True}
                    if self.path == "/state":
                        counts = dict.fromkeys(CHOICES, 0)
                        counts.update(dict(db.execute("SELECT choice, count(*) FROM votes GROUP BY choice")))
                        return 200, {"counts": counts, "total": sum(counts.values())}
                    if self.path.startswith("/receipts/") and KEY.fullmatch(self.path[10:]):
                        row = db.execute("SELECT * FROM votes WHERE id=?", (self.path[10:],)).fetchone()
                        if row:
                            return 200, dict(row)
                        raise Problem(404, "Ilyen nyugta még nincs.")
                if self.command == "POST" and self.path == "/votes":
                    return save(db, self.body())
        except sqlite3.Error:
            logging.exception("SQLite operation failed")
            raise Problem(503, "A tároló átmenetileg nem elérhető.")
        raise Problem(404, "Ismeretlen művelet.")


if __name__ == "__main__":
    initialize()
    serve(Store, 9000)
