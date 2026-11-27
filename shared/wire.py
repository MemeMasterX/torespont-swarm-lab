"""Small HTTP/JSON primitives shared by the two internal services."""
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CHOICES = ("same", "changed", "missing")
KEY = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")


def secret():
    token = Path(os.environ.get("TOKEN_FILE", "/run/secrets/store_token")).read_text().strip()
    if len(token) < 32:
        raise ValueError("A belső szolgáltatáskulcs túl rövid.")
    return token


class Problem(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message


class Handler(BaseHTTPRequestHandler):
    timeout = 8
    server_version = "Torespont"
    sys_version = ""

    def body(self):
        if self.headers.get_content_type() != "application/json":
            raise Problem(415, "JSON kérést várunk.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 2048:
                raise Problem(413, "Érvénytelen üzenetméret.")
            value = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError):
            raise Problem(400, "Hibás JSON.")
        if not isinstance(value, dict):
            raise Problem(400, "Objektumot várunk.")
        return value

    def respond(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        try:
            status, value = self.route()
        except Problem as error:
            status, value = error.status, {"error": error.message}
        try:
            self.respond(status, value)
        except (BrokenPipeError, ConnectionResetError):
            pass

    do_POST = do_GET

    def log_message(self, *args):
        # Receipt links are bearer-like identifiers. Keep them out of logs.
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 64


def serve(handler, default_port):
    address = (os.environ.get("BIND", "0.0.0.0"), int(os.environ.get("PORT", default_port)))
    server = Server(address, handler)
    print(f"{handler.__name__} listening on {address}", flush=True)
    server.serve_forever()
