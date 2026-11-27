"""End-to-end checks against the shipped three services, using fresh local storage."""
import concurrent.futures
import json
import tempfile
import uuid
from local import Lab, freeport
from client import call


def check(ok, what):
    if not ok:
        raise AssertionError(what)
    print("PASS  " + what, flush=True)


def main():
    with tempfile.TemporaryDirectory() as directory:
        lab = Lab(directory)
        try:
            dbport = freeport()
            db = lab.database(dbport)
            api_ports, processes = [], {}
            for slot in range(1, 4):
                port = freeport()
                proc = lab.api(port, dbport, slot)
                api_ports.append(port)
                task = call(f"http://127.0.0.1:{port}", "/api/probe")[1]["instance"]
                processes[task["id"]] = (proc, port, slot)
            webport = freeport()
            lab.web(webport, api_ports)
            base = f"http://127.0.0.1:{webport}"
            check(call(base, "/api/state")[1]["total"] == 0, "Az új adatbázis üres.")
            ids = {call(base, "/api/probe")[1]["instance"]["id"] for _ in range(6)}
            check(ids == set(processes), "Mindhárom API-folyamat kiszolgált kérést.")
            key = str(uuid.uuid4())
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                votes = list(pool.map(lambda _: call(base, "/api/votes", "same", key), range(24)))
            check(sorted(s for s, _ in votes) == [200]*23 + [201], "24 párhuzamos kérésből egy hozott létre rekordot.")
            receipt = votes[0][1]["receipt"]
            check(all(d["receipt"] == receipt for _, d in votes), "Mind a 24 válasz pontosan ugyanazt a nyugtát adta.")
            check(call(base, "/api/votes", "missing", key)[0] == 409, "Más tartalom azonos kulccsal 409-et ad.")
            check(call(base, "/api/votes", "same", "bad")[0] == 400, "Hibás kulcsra 400 érkezik.")
            check(call(base, "/api/votes", "unlisted", str(uuid.uuid4()))[0] == 400, "Idegen válaszlehetőségre 400 érkezik.")
            check(call(f"http://127.0.0.1:{dbport}", "/state")[0] == 403, "Az adattár elutasítja a kulcs nélküli hozzáférést.")
            check(call(base, "/api/state")[1]["counts"] == {"same": 1, "changed": 0, "missing": 0}, "Az összesítésben pontosan egy szavazat van.")
            check(call(base, "/api/receipts/" + str(uuid.uuid4()))[0] == 404, "Ismeretlen nyugtára 404 érkezik.")
            writer, port, slot = processes[receipt["writer"]]
            writer.kill()
            writer.wait()
            remaining = [call(base, "/api/receipts/" + key) for _ in range(3)]
            check(any(s == 200 and d["receipt"] == receipt and d["instance"]["id"] != receipt["writer"]
                      for s, d in remaining), "Az író API leállítása után egy túlélő visszaolvasta a nyugtát.")
            lab.api(port, dbport, slot)
            check(call(f"http://127.0.0.1:{port}", "/api/probe")[1]["instance"]["id"] != receipt["writer"],
                  "A kézzel újraindított API új példányazonosítót kapott.")
            db.kill()
            db.wait()
            check(call(base, "/api/state")[0] == 503 and call(base, "/api/probe")[0] == 200,
                  "Leállított adattárnál az adatút 503-at, az API-próba 200-at ad.")
            lab.database(dbport)
            check(call(base, "/api/receipts/" + key)[1]["receipt"] == receipt, "Az adattár újraindítása után a teljes nyugta megmaradt.")
            print(json.dumps({"mode":"local-process","concurrent_posts":24,"new_records":1,
                              "receipt":receipt}, ensure_ascii=False))
        finally:
            lab.close()


if __name__ == "__main__":
    main()
