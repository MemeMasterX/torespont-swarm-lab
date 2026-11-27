"""Measure real Swarm recovery on the single-node Torespont teaching stack."""
import argparse
import collections
import fcntl
import json
import math
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from client import call

BASE = "http://127.0.0.1:8080"
API = "torespont_api"
DB = "torespont_db"
ROOT = Path(__file__).resolve().parents[1]


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=25).strip()


def running(service):
    ids = docker("service", "ps", "-q", "--no-trunc", "--filter", "desired-state=running", service).split()
    if not ids:
        return {}
    tasks = json.loads(docker("inspect", "--type", "task", *ids))
    return {r["ID"]: r for r in tasks if r["Status"]["State"] == "running"}


def until(title, fn, seconds=120):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = fn()
        if value:
            return value
        time.sleep(.45)
    raise RuntimeError(title + " – időtúllépés")


def stable(service, n, excluded=None):
    tasks = running(service)
    return tasks if len(tasks) == n and excluded not in tasks else None


def seen_through_web(wanted):
    seen = set()
    def one():
        try:
            status, data = call(BASE, "/api/probe")
            if status == 200:
                seen.add(data["instance"]["id"])
        except (OSError, ValueError):
            pass
        return sorted(wanted) if wanted <= seen else None
    return until("A webes útvonalon nem jelent meg minden várt példány", one)


def read_back(key, expected):
    try:
        status, data = call(BASE, "/api/receipts/" + key)
    except (OSError, ValueError):
        return None
    if status == 200 and data["receipt"] == expected:
        return data["instance"]["id"]
    return None


def monitor(key, receipt, stop, samples, start):
    while not stop.is_set():
        begin = time.monotonic()
        try:
            status, data = call(BASE, "/api/receipts/" + key, timeout=7)
            valid = status == 200 and data.get("receipt") == receipt
        except (OSError, ValueError):
            status, valid = 0, False
        samples.append({"at_s":round(begin-start, 3), "duration_ms":round((time.monotonic()-begin)*1000, 2),
                        "http":status, "receipt_ok":valid})
        stop.wait(.2)


def run(existing, report):
    if len(docker("node", "ls", "-q").split()) != 1:
        raise RuntimeError("A mérés helyi, egycsomópontos Swarmot igényel.")
    initial = int(docker("service", "inspect", "-f", "{{.Spec.Mode.Replicated.Replicas}}", API))
    if initial != 3:
        raise RuntimeError("A kiinduló API-célállapot 3 replika legyen.")
    tasks = until("A három API indulása", lambda: stable(API, 3))
    report["initial_tasks"] = seen_through_web(set(tasks))
    if existing:
        status, data = call(BASE, "/api/receipts/" + existing)
        if status != 200:
            raise RuntimeError("A megadott nyugta nem olvasható.")
    else:
        status, data = call(BASE, "/api/votes", "same", str(uuid.uuid4()))
        if status != 201:
            raise RuntimeError("Nem jött létre az új mérési szavazat.")
    receipt = data["receipt"]
    key, old = receipt["id"], receipt["writer"]
    if old not in tasks:
        raise RuntimeError("A nyugtát író feladat már kicserélődött. Futtasd a próbát új mérési szavazattal.")
    report["receipt_before"] = receipt
    print("Eredeti nyugta:", key, "| író:", old, flush=True)
    samples = report["api_failure_samples"] = []
    print("Skálázás: három API-példányról ötre.", flush=True)
    try:
        docker("service", "scale", "--detach=true", API + "=5")
        five = until("Öt futó API", lambda: stable(API, 5))
        report["scaled_tasks"] = seen_through_web(set(five))
        victim = five[old]
        print("Az író konténer leállítása:", old, flush=True)
        stop = threading.Event()
        started = time.monotonic()
        observer = threading.Thread(target=monitor, args=(key, receipt, stop, samples, started))
        observer.start()
        try:
            docker("kill", victim["Status"]["ContainerStatus"]["ContainerID"])
            def replaced():
                current = stable(API, 5, old)
                if current:
                    return next((tid for tid, item in current.items()
                                 if item["Slot"] == victim["Slot"] and tid != old), None)
            new = until("Új feladat ugyanabban a slotban", replaced)
            report["replacement_running_s"] = round(time.monotonic()-started, 3)
            seen_through_web({new})
            report["replacement_observed_http_s"] = round(time.monotonic()-started, 3)
            report["replacement"] = {"old":old, "new":new, "slot":victim["Slot"]}
            report["reader_after_api_kill"] = until("Nyugta visszaolvasása", lambda: read_back(key, receipt))
        finally:
            stop.set()
            observer.join()
        ok = [s["duration_ms"] for s in samples if s["receipt_ok"]]
        report["api_failure_window"] = {
            "n":len(samples), "successful_receipt_reads":len(ok), "errors":len(samples)-len(ok),
            "p95_success_ms":sorted(ok)[math.ceil(.95*len(ok))-1] if ok else None,
            "http_status_counts":dict(collections.Counter(s["http"] for s in samples))
        }
        if not ok:
            raise RuntimeError("Az API-kiesési ablakban minden nyugtaolvasás sikertelen volt.")
        print("Cseretask:", new, "| helyreállási minták:", report["api_failure_window"], flush=True)
        before = until("Adatbázis indulása", lambda: stable(DB, 1))
        old_db = next(iter(before))
        print("Adatbázis-task cseréje a megnevezett köteten.", flush=True)
        docker("service", "update", "--force", "--detach=true", DB)
        after = until("Új adatbázis-task", lambda: stable(DB, 1, old_db))
        report["reader_after_db_replacement"] = until("Tartóssági próba", lambda: read_back(key, receipt))
        check_status, check_data = call(BASE, "/api/receipts/" + key)
        if check_status != 200 or check_data["receipt"] != receipt:
            raise RuntimeError("A záró nyugtaellenőrzés sikertelen.")
        report.update(db_tasks=[old_db,next(iter(after))], receipt_after=check_data["receipt"])
    finally:
        docker("service", "scale", "--detach=true", API + "=3")
        until("Visszaskálázás", lambda: stable(API, 3))
    report["result"] = "PASS"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--ask", action="store_true", help="interaktívan bekéri a nyugta azonosítóját")
    source.add_argument("--receipt", type=lambda v: str(uuid.UUID(v)), help="a közönség egyik friss nyugtája")
    args = parser.parse_args()
    if args.ask:
        try:
            args.receipt = str(uuid.UUID(input("Illeszd be a friss nyugta azonosítóját: ").strip()))
        except ValueError:
            parser.error("Érvényes UUID szükséges.")
    started_at = datetime.now(timezone.utc)
    report = {"mode":"single-node-docker-swarm", "started_utc":started_at.isoformat(), "result":"FAIL"}
    path = ROOT / "evidence" / ("swarm-" + started_at.strftime("%Y%m%d-%H%M%S-%f") + ".json")
    path.parent.mkdir(exist_ok=True)
    lock_file = path.parent / ".experiment.lock"
    with lock_file.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(2, "Ebben a projektben egy Swarm-kísérlet már fut.\n")
        try:
            run(args.receipt, report)
        except Exception as error:
            report["error"] = str(error)
            raise
        finally:
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(report["result"], "·", path, flush=True)
