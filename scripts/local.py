"""Start the actual components as local processes for development and rehearsal."""
import argparse
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def freeport():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ready(port, path="/health", seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urlopen(f"http://127.0.0.1:{port}{path}", timeout=1) as r:
                if r.status == 200:
                    return
        except OSError:
            time.sleep(.08)
    raise RuntimeError(f"A szolgáltatás nem indult el: {port}{path}")


class Lab:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.token_file = self.folder / "store.token"
        if not self.token_file.exists():
            fd = os.open(self.token_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(secrets.token_urlsafe(48))
        self.children = []

    def start(self, cmd, port, **env):
        proc = subprocess.Popen(cmd, cwd=ROOT, env={
            **os.environ, **env, "PORT": str(port), "BIND": "127.0.0.1",
            "TOKEN_FILE": str(self.token_file.resolve()), "PYTHONPATH": str(ROOT / "shared"),
            "PYTHONDONTWRITEBYTECODE": "1"
        })
        self.children.append(proc)
        ready(port)
        if proc.poll() is not None:
            raise RuntimeError("A port foglalt, vagy a folyamat leállt.")
        return proc

    def database(self, port):
        return self.start([sys.executable, "db/server.py"], port,
                          DB_PATH=str((self.folder / "votes.sqlite3").resolve()))

    def api(self, port, dbport, slot):
        return self.start([sys.executable, "api/server.py"], port,
                          STORE_HOST="127.0.0.1", STORE_PORT=str(dbport),
                          TASK_ID=uuid.uuid4().hex, TASK_SLOT=str(slot))

    def web(self, port, apis):
        return self.start(["node", "web/server.mjs"], port,
                          API_ORIGINS=",".join(f"http://127.0.0.1:{p}" for p in apis))

    def close(self):
        for proc in reversed(self.children):
            if proc.poll() is None:
                proc.terminate()
        for proc in self.children:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--data", default=str(ROOT / ".local"))
    args = p.parse_args()
    lab = Lab(args.data)
    def stop(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        dbport = freeport()
        lab.database(dbport)
        ports = []
        for slot in range(1, 4):
            port = freeport()
            lab.api(port, dbport, slot)
            ports.append(port)
        lab.web(args.port, ports)
        print(f"Helyi folyamatpróba (Docker nélkül): http://localhost:{args.port}", flush=True)
        while all(p.poll() is None for p in lab.children):
            time.sleep(.5)
    except KeyboardInterrupt:
        pass
    finally:
        lab.close()
