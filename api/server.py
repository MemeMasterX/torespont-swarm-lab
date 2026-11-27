"""Stateless application API. Task identity is injected by Docker Swarm."""
import http.client
import json
import os
import socket

from wire import CHOICES, KEY, Handler, Problem, secret, serve

DB_HOST = os.environ.get("STORE_HOST", "db")
DB_PORT = int(os.environ.get("STORE_PORT", 9000))
INSTANCE = {"id": os.environ.get("TASK_ID", socket.gethostname()),
            "slot": os.environ.get("TASK_SLOT", "local")}
TOKEN = secret()


def store(method, path, value=None):
    conn = http.client.HTTPConnection(DB_HOST, DB_PORT, timeout=5)
    try:
        body = None if value is None else json.dumps(value).encode()
        conn.request(method, path, body, {"Content-Type": "application/json", "X-Store-Token": TOKEN})
        result = conn.getresponse()
        return result.status, json.loads(result.read())
    except (OSError, http.client.HTTPException, ValueError):
        raise Problem(503, "Az adatbázis jelenleg nem érhető el.")
    finally:
        conn.close()


class Api(Handler):
    def route(self):
        if self.command == "GET":
            if self.path in ("/health", "/api/probe"):
                return 200, {"instance": INSTANCE}
            if self.path == "/api/state":
                status, data = store("GET", "/state")
                return status, {**data, "instance": INSTANCE}
            if self.path.startswith("/api/receipts/") and KEY.fullmatch(self.path[14:]):
                status, data = store("GET", self.path[4:])
                return status, {"receipt": data, "instance": INSTANCE} if status == 200 else data
        if self.command == "POST" and self.path == "/api/votes":
            value = self.body()
            key = self.headers.get("Idempotency-Key", "")
            choice = value.get("choice")
            if not KEY.fullmatch(key) or choice not in CHOICES:
                raise Problem(400, "Érvényes UUIDv4 kulcs és megadott válasz szükséges.")
            status, data = store("POST", "/votes", {
                "id": key, "choice": choice, "writer": INSTANCE["id"], "slot": INSTANCE["slot"]
            })
            return status, {"receipt": data, "instance": INSTANCE} if status in (200, 201) else data
        raise Problem(404, "Ismeretlen végpont.")


if __name__ == "__main__":
    serve(Api, 8000)
