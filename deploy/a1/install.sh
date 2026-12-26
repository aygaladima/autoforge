#!/bin/bash
# Dedicated Ubuntu host only. Does not start services or create cloud resources.
set -euo pipefail
umask 077
[[ $EUID == 0 && $(uname -sm) == 'Linux aarch64' && $PWD == /opt/autoforge ]]
[[ $(docker info --format '{{.Architecture}}') == aarch64 ]]
docker compose version
command -v openssl
command -v systemctl
[[ ! -e /etc/autoforge && ! -e /var/lib/autoforge ]]
install -d -m 0700 /etc/autoforge /var/lib/autoforge
install -d -m 0700 -o 10001 -g 10001 /var/lib/autoforge/{backups,growth}
install -m 0600 deploy/a1/policy.json /etc/autoforge/
openssl rand -hex 32 > /etc/autoforge/backup.key
openssl rand -base64 32 | tr '+/' '-_' > /etc/autoforge/mfa.key
chown 10001:10001 /etc/autoforge/{backup,mfa}.key
install -m 0644 deploy/a1/*.service deploy/a1/*.timer /etc/systemd/system/
systemctl daemon-reload
echo 'Installed disabled. Follow OCI-A1.md before startup.'
