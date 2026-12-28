# AutoForge · Frankfurt A2 trial runbook

**Current decision — remain disabled.** The owner reports an already staged ARM64 Ubuntu 24.04 host on an unupgraded promotional account. The application has no verified live enrollment. Check costs now even while the application is off. VM.Standard.A2.Flex consumes promotional credits. Never treat this machine as Always Free.

Start with [the single owner checklist](ORACLE-DEPLOYMENT.md). It replaces the earlier staging instructions. Leave the existing VM, SSH, Docker, VCN, subnet, Oracle iptables and netfilter-persistent intact. Do not rerun stage.sh, enable UFW or open any additional port.

|Decision|Authority|
|---|---|
|Can the owner fund a private run?|[Billing evidence and rate card](ORACLE-FUNDING.md)|
|Which schedule should remain and who can stop the VM?|[Reconciliation, guardian and supervised fallback](ORACLE-SECURITY.md)|
|Can the ledger and suppression history survive tenancy loss?|[Restoration and writer fencing](ORACLE-RECOVERY.md)|

The owner's execution cutoff is **1 January 2027 at 00:00 UTC / 01:00 WAT**. Never move it forward. The development handover date of January 8 has no bearing on funding. An earlier funding or security risk wins.

## Safety model

The A2 supervisor runs under systemd at boot and every 30 seconds. It verifies the original machine, source, credentials, exact image IDs, volume, writer, clock, funding and signed external heartbeat. It starts the private stack only on approval. Docker restart is off for every long-running container. Up to three recovery starts in an hour are permitted. A stale application heartbeat fails closed after 150 seconds. A missing or invalid external permit blocks a new pulse. A stop latch persists across reboot and prohibits silent recovery. Verify actual reboot and crash recovery on the owner host in a separately authorized window.

The independent guard is for an existing authorized Linux host, outside this VM and its failure domain. It uses a distinct read profile, restricted SOFTSTOP profile, pinned schedule and signed permits. It never starts or terminates a resource. The application has no cloud credentials. The independent guard controls the earlier funding deadline. Oracle Resource Scheduler provides a separate fixed backstop. Neither service can guarantee a zero bill. Loss of both control paths requires an operator. No additional host or subscription is authorized. Without the prerequisites, keep the application off and use the supervised procedure.

## Resource and operating limits

|Private service|CPU quota|MiB|
|---|---:|---:|
|Loopback TLS edge|0.10|192|
|API and authenticated dashboard|0.20|768|
|Single worker with offline LibreOffice|0.60|2048|
|Isolated acquisition tick|0.10|384|

These are Linux limits. The owner reported two OS CPUs, one OCPU, 8 GB RAM and 50 GB boot disk. Check the host and Docker separately. The probe requires at least one CPU, 6 GiB total memory, 1 GiB available and both 4 GiB and 10% disk free. Allow additional headroom for Ubuntu, Docker, conversions, SQLite and backups. Docker logs rotate at 5 MB × 3 per service. Monitor system journal size, OOM events, recovery age and the independent guard. Do not rely solely on a dashboard that disappears on shutdown.

Private mode keeps campaigns off. Pre-launch mode permits only approved local editorial jobs in a networkless container with its own register. See [the acquisition engine](growth/README.md). The USD catalogue, customer access, owner MFA, staff mutual TLS and worker leases remain in place. No real external leads, sends or sales are implied. The release does not authorize Paystack, financial tests, live payments, currency conversion, Bachs, ComitPay, campaigns, public traffic or paid services.
