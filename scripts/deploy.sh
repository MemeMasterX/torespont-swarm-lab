#!/usr/bin/env bash
# Dedicated, single-node teaching installation. Keeps the named data volume on redeploy.
set -euo pipefail
cd "$(dirname "$0")/.."
if ! docker info >/dev/null; then
  echo 'A telepítéshez futó Docker Engine szükséges.' >&2; exit 1
fi
state=$(docker info -f '{{.Swarm.LocalNodeState}}')
if [[ "$state" = inactive ]]; then
  init_options=()
  if [[ -n "${ADVERTISE_ADDR:-}" ]]; then init_options+=(--advertise-addr "$ADVERTISE_ADDR"); fi
  docker swarm init "${init_options[@]}" >/dev/null
fi
if [[ "$(docker info -f '{{.Swarm.ControlAvailable}}')" != true ]]; then
  echo 'Futtasd a Swarm manageren.' >&2; exit 1
fi
if [[ "$(docker node ls -q | wc -l | tr -d ' ')" != 1 ]]; then
  echo 'Ez a helyi image-eket használó telepítő egycsomópontos bemutatóhoz készült.' >&2; exit 1
fi
manager_id=$(docker info -f '{{.Swarm.NodeID}}')
docker node update --label-add torespont_store=true "$manager_id" >/dev/null
if ! docker secret inspect torespont_store_token >/dev/null 2>&1; then
  python3 -c 'import secrets; print(secrets.token_urlsafe(48))' | docker secret create torespont_store_token - >/dev/null
fi
export IMAGE_TAG
IMAGE_TAG=$(python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
digest = sha256()
for part in ("api", "db", "web", "shared"):
    for p in sorted(Path(part).rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            digest.update(str(p).encode() + b"\0" + p.read_bytes() + b"\0")
print(digest.hexdigest()[:12])
PY
)
for service in web api db; do
  docker build -f "$service/Dockerfile" -t "torespont-$service:$IMAGE_TAG" .
done
docker stack deploy --resolve-image never --compose-file stack.yml torespont
# Wait until the whole request path answers.
for ((attempt=0; attempt<120; attempt++)); do
  if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8080/api/state >/dev/null 2>&1; then
    docker stack services torespont
    echo 'A szavazólabor elérhető: http://localhost:8080'
    exit 0
  fi
  sleep 1
done
docker stack ps --no-trunc torespont >&2
echo 'A stack nem vált elérhetővé a várakozási idő alatt.' >&2
exit 1
