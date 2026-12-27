#!/bin/bash
# One disposable test. No named volumes, persistent activation or real timer.
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm --pull=never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 64 --cpus=.10 --memory=384m --memory-swap=384m \
  --tmpfs /tmp:rw,noexec,nodev,nosuid,size=32m --tmpfs /data:rw,noexec,nodev,nosuid,uid=10001,size=32m \
  --mount "type=bind,readonly,src=$PWD/checks,dst=/app/checks" \
  autoforge-sandbox:local sh -ec '
    test "$(cat /sys/fs/cgroup/memory.max)" = 402653184
    test "$(cat /sys/fs/cgroup/pids.max)" = 64
    read quota period < /sys/fs/cgroup/cpu.max
    test "$((quota*10))" = "$period"
    python -m checks.fallback prepare --approve-fixtures
    python -m checks.fallback tick | grep prepared
    python -m checks.fallback tick | grep held
    python -m checks.fallback stop | grep stopped'
