# RC1 operations, dependencies and cost boundaries

## Continuous work

The API, one worker and the HTTPS edge use persistent Docker services with restart policies. Enable Docker at host boot only on the approved machine. Keep one writable local SQLite volume per installation. No network filesystem, extra queue server, hosted database, external AI model, subscription or permanent interactive session is needed. The worker polls for durable orders, schedules retries and performs housekeeping. A missed heartbeat or failed job needs review. Restart policies do not repair corrupt state or automatically restart every unhealthy process.

## Optional independent timers

No timer has been enabled. Use the example systemd user units in deploy/systemd only after separate authorization for scheduled operation. Inspect all paths and choose an existing protected account. Never add arbitrary users to the Docker group. A user manager must remain active after logout. An administrator can configure lingering on a trusted server. Use systemd with a working clock and timezone data. Windows desktop sleep interrupts timers.

* **Draft preparation** runs the reviewed API image in a networkless disposable container against a separate, writable register at ~/autoforge-review/register.sqlite. Prepare the register and approvals in [growth/PHASE7.md](growth/PHASE7.md). Give only the mapped container UID and trusted operator access to that directory. Use synthetic contacts only. The timer checks hourly, uses the Africa/Lagos calendar, skips paused campaigns and commits a maximum of one edition per offer per week. No backfill after the selected day. No email, submission or public post is sent.
* **External monitoring** runs checks/monitor.py with standard Python on a separate trusted Linux host. Place the reviewed source at ~/autoforge. Copy deploy/systemd/probe.env.example to ~/.config/autoforge/probe.env with mode 0600 and configure paths to the trusted CA, individual client certificate and key, and a recent encrypted archive copy. Never supply the backup decryption key. Use a separately approved private route to 9443 with valid hostname verification. A staff certificate grants sensitive access. Restrict the monitor host. The probe checks every two minutes. Exit 0 means healthy, 1 signals an alert including intentional pause, and 2 means the probe failed. No alert delivery service is installed. Configure an approved receiver for nonzero exits and missing results, assign a human responder, and demonstrate acknowledgement before launch.

For either host, copy only its matching .service and .timer to ~/.config/systemd/user. Validate with systemd-analyze --user verify and reload the user manager with systemctl --user daemon-reload. Run the selected service once in private rehearsal, inspect journalctl --user -u UNIT.service, then enable the timer only after approval with systemctl --user enable --now UNIT.timer. Replace UNIT with autoforge-drafts or autoforge-probe. Verify with systemctl --user list-timers. Stop with systemctl --user disable --now UNIT.timer and check for any still-running service. Pause the acquisition register separately. Application pause does not manage external timers.

## Dependency and cost register

|When|Service or resource|Credential or input|Potential expense|
|---|---|---|---|
|Private runtime|Existing x64 machine, encrypted disk, backup media, power, OS, accurate clock, Docker and Compose|Trusted administrator, limited Docker access|Hardware, electricity, disk, support, OS or Docker Desktop licence if ineligible for free use|
|Private access|TLS server, staff certificate issuer, browser, MFA app, customer accounts|Server chain and key, staff CA and client certificates, individual passwords and authenticator seeds, separate MFA encryption key|Certificate issuance or renewal, key custody, identity recovery|
|Recovery|Separate encrypted archive copies, recovery host, access controls|Backup key stored apart from archives, verified release, matching state, credentials and register|Off-site storage, replacement machine, restore drills|
|Build or maintenance|Image, Debian and Python registries, source control, security advisories, test browser dependencies|Network trust, GitHub credentials for private changes or review only|Network, CI quotas, scanning services and operator time|
|Monitoring and timers|systemd, second host, protected route, alert receiver, incident responder|Restricted monitor certificate, receiver-specific token only if authorized|Host, private network, paging or notification fees|
|Future merchant operation|Paystack business approval, USD acceptance and settlement, provider dashboard and HTTPS callbacks|Merchant identity and banking documents go directly to the provider. Separate test and live secrets require separate authorizations|Processing and cross-border fees, settlement terms, refund and dispute liabilities, bank fees, taxes|
|Future public service|Hosting, DNS, trusted public TLS, hardened ingress, capacity and support|Owner-controlled domain, hosting account, deployment credentials, incident access|Hosting, renewal, bandwidth, backups, security review and applicable compliance costs|
|Future acquisition|Authorized channels, opted-in sender, suppression and unsubscribe, analytics and permitted search or opportunity sources|Channel ownership, sender authentication, approved recipient records and source permissions|Mail or platform fees, domain, campaign spend, compliance and support time|
|Publication|Approved originals, licensing, privacy and refund terms, applicable taxation|Documented rights and owner sign-off|Legal review, software compatibility testing and registration|

The budget is zero additional spend. Use approved existing resources only. No external service listed here is provisioned by the package. Never assume that a free tier covers commercial use.
