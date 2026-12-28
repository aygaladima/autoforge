#!/bin/bash
# Disposable, local only. No OCI session, real secrets, funded stack or host timer.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest checks.test_trial checks.test_a2_final
docker run --rm --pull=never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 64 --cpus=.10 --memory=384m --memory-swap=384m \
  --tmpfs /tmp:rw,noexec,nodev,nosuid,size=32m --tmpfs /register:rw,noexec,nodev,nosuid,uid=10001,size=64m \
  --mount "type=bind,readonly,src=$PWD/checks,dst=/app/checks" \
  -e GROWTH_REGISTER=/register/register.sqlite autoforge-sandbox:local sh -ec '
    python -m growth.operator init
    python -c "import checks.a2_tick as t; pressure=bytearray(192*2**20); t.tick()"
    python -m checks.a2_tick'
AUTOFORGE_A2_FIXTURE=1 python3 checks/private.py
