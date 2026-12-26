#!/bin/bash
# Disposable qualification on a native, approved host. No deployment mounts or network.
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -sm)" = 'Linux aarch64'
AUTOFORGE_A1=1 python3 checks/preflight.py
safe=(docker run --rm --pull never --network none --read-only --cap-drop ALL
      --security-opt no-new-privileges --pids-limit 128 --cpus 1.1 --memory 3g
      --memory-swap 3g --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m -e HOME=/tmp)
"${safe[@]}" -i -e PYTHONPATH=/app autoforge-worker:local python - < checks/a1_drill.py
"${safe[@]}" -v "$PWD/checks:/app/checks:ro" autoforge-sandbox:local \
  python -m unittest growth.test_phase8
"${safe[@]}" -v "$PWD/checks:/app/checks:ro" autoforge-worker:local \
  python -m checks.portfolio --arm64
