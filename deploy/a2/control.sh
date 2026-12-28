#!/bin/bash
# Upgrade the existing, disabled stage. No provisioning, key overwrite or launch.
set -euo pipefail
umask 077
cd /opt/autoforge
export PYTHONDONTWRITEBYTECODE=1
ETC=/etc/autoforge-a2
BASE=/var/lib/autoforge-a2
[[ $EUID == 0 && ${2:-} =~ ^[0-9a-f]{40}$ ]]
[[ $(git rev-parse HEAD) == "$2" && $(git branch --show-current) == main ]]
[[ -z $(git status --porcelain --ignored) && -d $ETC && -d $BASE ]]
[[ -z $(find . \( ! -user root -o -perm /022 -o -type l \) -print -quit) ]]
case "$1" in
  prepare)
    [[ ! -e $BASE/history.json && ! -e $BASE/stopped && ! -e $BASE/requests/stop ]]
    if systemctl is-active --quiet autoforge-a2.timer || systemctl is-enabled --quiet autoforge-a2.timer; then exit 1; fi
    systemd-analyze verify deploy/a2/autoforge-a2.{service,timer}
    for file in rates.json approval.json; do
      if [[ ! -e $ETC/$file ]]; then install -m 600 "deploy/a2/$file" "$ETC/$file"; fi
    done
    install -d -m 700 "$BASE/packages"
    install -m 644 deploy/a2/autoforge-a2.{service,timer} /etc/systemd/system/
    systemctl daemon-reload
    python3 -B -m checks.a2 probe
    ;;
  preflight|initialize|enroll) python3 -B -m checks.a2 "$1" "$2" ;;
  start)
    [[ -f $BASE/history.json ]]
    python3 -B -m checks.a2 enroll "$2"
    systemctl start autoforge-a2.service
    systemctl enable --now autoforge-a2.timer
    ;;
  *) echo 'Expected prepare, preflight, initialize, enroll or start' >&2; exit 2 ;;
esac
