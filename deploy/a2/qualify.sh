#!/bin/bash
# Disposable native qualification only on the disabled, trusted A2.
set -euo pipefail
cd /opt/autoforge
export PYTHONDONTWRITEBYTECODE=1
[[ $EUID == 0 && $(uname -m) == aarch64 && $1 =~ ^[a-f0-9]{40}$ && $(git rev-parse HEAD) == "$1" ]]
[[ -z $(git status --porcelain --ignored) && -z $(docker ps -q) ]]
[[ ! -e /var/lib/autoforge-a2/history.json && ! -e /var/lib/autoforge-a2/stopped ]]
[[ $(docker info --format '{{.CgroupVersion}}') == 2 ]]
tools=/var/lib/autoforge-a2/qualification
install -d -m 700 "$tools"
if [[ -f $tools/revision ]]; then
    [[ $(cat "$tools/revision") == "$1" ]]
else
    for image in autoforge-sandbox:local autoforge-worker:local; do
        if docker image inspect "$image" >/dev/null 2>&1; then
            echo "Keep existing image. Verify and preserve it before building." >&2
            exit 1
        fi
    done
    printf '%s\n' "$1" > "$tools/revision"
fi
python3 -B -m checks.a2 probe
python3 -m venv "$tools/venv"
source "$tools/venv/bin/activate"
python -m pip install --only-binary=:all: --require-hashes -r requirements-linux-arm64.lock
edge=$(awk '/image: nginx:/{print $2}' compose.private.yaml)
docker pull --platform linux/arm64 "$edge"
for role in sandbox worker; do
    image="autoforge-$role:local"
    if ! docker image inspect "$image" >/dev/null 2>&1; then
        file=Dockerfile
        if [[ $role == worker ]]; then file=Dockerfile.worker; fi
        docker build --no-cache --platform linux/arm64 -f "$file" -t "$image" .
    fi
done
bash checks/a2-smoke.sh
bash checks/compact-smoke.sh
python checks/compact.py | tee "$tools/performance"
python3 -B -m checks.a2 probe
docker image inspect --format '{{.Id}}' autoforge-sandbox:local autoforge-worker:local "$edge" > "$tools/passed.tmp"
mv "$tools/passed.tmp" "$tools/passed"
