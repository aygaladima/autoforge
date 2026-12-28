#!/bin/bash
# Stage an inert template and units once. Never touch a running stack or install secrets.
set -euo pipefail
umask 077
cd /opt/autoforge
[[ $EUID == 0 && $(uname -sm) == 'Linux aarch64' ]]
[[ ${1:-} =~ ^[0-9a-f]{40}$ && $(git rev-parse HEAD) == "$1" ]]
[[ $(git branch --show-current) == main && -z $(git status --porcelain --ignored) ]]
[[ -z $(find . \( ! -user root -o -perm /022 -o -type l \) -print -quit) ]]
[[ ! -e /etc/autoforge-a2 && ! -e /var/lib/autoforge-a2 ]]
for unit in autoforge-a2.timer autoforge-a2.service; do
    [[ ! -e /etc/systemd/system/$unit ]]
    ! systemctl is-active --quiet "$unit" || exit 1
    ! systemctl is-enabled --quiet "$unit" || exit 1
done
[[ $(timedatectl show -p NTPSynchronized --value) == yes ]]
[[ -z $(docker ps -aq --filter label=com.docker.compose.project=autoforge-a2) ]]
[[ -z $(docker volume ls -q --filter name=autoforge-a2) ]]
python3 -B -m checks.a2 probe
systemd-analyze verify deploy/a2/autoforge-a2.{service,timer}
install -d -m 0700 /etc/autoforge-a2 /var/lib/autoforge-a2
install -d -m 0700 /var/lib/autoforge-a2/packages
install -d -m 0755 /var/lib/autoforge-a2/status
install -d -m 0700 -o 10001 -g 10001 /var/lib/autoforge-a2/{growth,requests,backups}
install -m 0600 deploy/a2/funding.json /etc/autoforge-a2/funding.json
install -m 0644 deploy/a2/autoforge-a2.{service,timer} /etc/systemd/system/
systemctl daemon-reload
python3 -B -m checks.a2 inspect
