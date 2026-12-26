#!/bin/bash
# Run on a dedicated native ARM64 Linux build host with no other AutoForge stack.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == 'Linux aarch64' ]] || { echo 'Native ARM64 Linux required' >&2; exit 1; }
edge=$(awk '/image: nginx:/{print $2}' compose.private.yaml)
docker pull --platform linux/arm64 "$edge"
docker build --platform linux/arm64 -t autoforge-sandbox:local .
docker build --platform linux/arm64 -f Dockerfile.worker -t autoforge-worker:local .
for image in "$edge" autoforge-sandbox:local autoforge-worker:local; do
  [[ $(docker image inspect --format '{{.Os}}/{{.Architecture}}' "$image") == linux/arm64 ]]
  docker image inspect --format '{{.Id}}' "$image"
done
AUTOFORGE_A1=1 python3 checks/preflight.py
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --cpus 1.1 --memory 3g --pids-limit 128 --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m \
  -e PYTHONPATH=/app -i autoforge-worker:local python - < checks/rehearse.py
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --cpus 1.1 --memory 3g --pids-limit 128 --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m \
  -e PYTHONPATH=/app -i autoforge-worker:local python - < checks/a1_drill.py
