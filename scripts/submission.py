"""Prepare a hand-in from the real repository, running tunnel and successful Swarm evidence."""
import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from client import call

ROOT = Path(__file__).resolve().parents[1]


def command(*args):
    return subprocess.check_output(args, cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="az elindított Töréspont nyilvános HTTPS-címe")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    parts = urlsplit(base)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password or parts.path or parts.query or parts.fragment:
        parser.error("A nyilvános alkalmazás HTTPS-gyökércímét add meg.")
    files = sorted((ROOT / "evidence").glob("swarm-*.json"))
    if not files:
        parser.error("Előbb futtasd a scripts/experiment.py Swarm-próbát.")
    proof_file = files[-1]
    proof = json.loads(proof_file.read_text())
    if proof["result"] != "PASS":
        parser.error("A legutóbbi Swarm-mérés sikertelen volt. Nézd meg a jegyzőkönyvet.")
    repo = json.loads(command("gh", "repo", "view", "--json", "url,visibility,defaultBranchRef"))
    if repo["visibility"] != "PUBLIC":
        parser.error("A tároló láthatósága jelenleg nem nyilvános.")
    commit = command("git", "rev-parse", "HEAD")
    remote = command("git", "ls-remote", "origin", "refs/heads/" + repo["defaultBranchRef"]["name"])
    if not remote or remote.split()[0] != commit or command("git", "status", "--porcelain", "--untracked-files=normal"):
        parser.error("A beadás előtt commitold és pushold a beadandó változatot az origin alapértelmezett ágára.")
    receipt = proof["receipt_before"]
    status, result = call(base, "/api/receipts/" + receipt["id"])
    if status != 200 or result.get("receipt") != receipt:
        parser.error("Ez a cím nem adta vissza a helyi Swarm-mérés eredeti nyugtáját.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    text = f"""# Töréspont – beadási adatlap

| Tétel | Érték |
|---|---|
| GitHub | {repo['url']} |
| Forráskód a beadáskor | {repo['url']}/tree/{commit} |
| Élő alkalmazás | {base} |
| Ellenőrzés ideje (UTC) | {now} |
| Swarm-mérés | {proof_file.name} |
| Mért nyugta | `{receipt['id']}` |
| Régi API-task | `{proof['replacement']['old']}` |
| Új API-task | `{proof['replacement']['new']}` |
| Csere megjelent HTTP-n | {proof['replacement_observed_http_s']} s |
| Sikeres nyugtaolvasások / összes minta az API-csere alatt | {proof['api_failure_window']['successful_receipt_reads']} / {proof['api_failure_window']['n']} |

A nyilvános végpont az ellenőrzéskor ugyanazt a teljes nyugtát adta, amelyet a Swarm-próba az író API leállítása és az adatbázis-task cseréje előtt elmentett.

A beadáshoz ezt az adatlapot és a mellette található JSON-jegyzőkönyvet csatold. Quick Tunnel használatakor az alkalmazás címe a tunnel folyamatának leállításáig él.
"""
    dest = ROOT / "evidence" / "BEADAS.md"
    # Keep the last good output intact if the preceding checks fail.
    temp = dest.with_suffix(".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, dest)
    print(dest)


if __name__ == "__main__":
    main()
