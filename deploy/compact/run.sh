#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
case "$*" in
  "prepare --approve-fixtures"|"tick"|"stop") ;;
  *) exit 2 ;;
esac
docker volume inspect autoforge-compact-fixtures >/dev/null
exec docker run --rm --pull=never --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 64 --cpus=.10 --memory=384m --memory-swap=384m \
  --tmpfs /tmp:rw,noexec,nodev,nosuid,size=32m \
  --mount type=volume,src=autoforge-compact-fixtures,dst=/data \
  --mount "type=bind,readonly,src=$PWD/checks,dst=/app/checks" \
  autoforge-sandbox:local python -m checks.fallback "$@"
