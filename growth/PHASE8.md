# Independent acquisition · operator guide

This is a private, deterministic Python service. No AI account, paid API, public site or merchant approval is needed for rehearsal. No cloud tenancy, free capacity, channel, public origin or data source has been activated. Use only existing owner-approved resources with verified zero incremental cost. The software runs on a persistent Linux host after logout. This development workspace alone offers no uptime guarantee.

For OCI A1 use [the integrated host instructions](../OCI-A1.md) and its single system timer. The standalone user service below is for other installations.

## First run

Use the approved checkout, Python 3.12 virtual environment and locked dependencies as in [owner setup](../OWNER.md). Use local encrypted storage and a dedicated unprivileged account. Keep the register, operator terminal, policies and keys away from the public document root. Never use the orders database as the register. Back up an existing Phase 7 register first. Use one scheduler per register.

```sh
umask 077
export GROWTH_REGISTER="$HOME/autoforge-review/register.sqlite"
mkdir -p "$HOME/autoforge-review"
python -m growth.operator init
python -m growth.operator dashboard
```

Init adds tables to the existing consent register and preserves existing controls. New registers start paused. The terminal dashboard accepts the commands shown below and refreshes after actions. Type quit to exit. The same commands can be passed to `python -m growth.operator` from a trusted shell. No remote admin port exists.

**Emergency stop** — `python -m growth.operator stop` blocks new polls, editions and dispatches. It cancels open external drafts and pending Phase 7 drafts. It cannot recall requests already in flight. Revoke any channel credentials separately. Keep withdrawal processing available. Stop the private API separately for payment or delivery incidents. Reports and privacy cleanup continue while paused.

## Disposable test only

Use an empty register for the following commands. The last number is an example expiry in Unix seconds. Change it to the end of the authorized test window. Day 0 is Monday in Africa/Lagos. Use today's weekday and an elapsed hour for an immediate rehearsal.

```sh
python -m growth.operator source demo fixture fixture 3600 'synthetic test only' 1799366400
python -m growth.operator enable demo
python -m growth.operator approve followup-v1
python -m growth.operator schedule followup-v1 0 9
python -m growth.operator start
python -m growth.operator serve
```

Serve polls the local calendar every minute. End the foreground process with Ctrl+C. Run it again to resume. Use tick for a single pass. Stop the register when finished. Start reopens existing approved campaigns and enabled sources. Use pause OFFER, unschedule OFFER and disable NAME to narrow access before restarting.

For an automated disposable demonstration run `python -m unittest growth.test_phase8 -v`. It creates a temporary register, starts a paused worker, runs a delayed poll without a second campaign command, terminates and restarts workers, replays a feed and checks one opportunity and one draft. Other tests cover failures, approval, suppression, encrypted recovery, reports and simulated transports. No real addresses or servers are needed.

## Continuous host operation

After host approval, use the [RC1 timer instructions](../OPERATIONS-RC1.md) for the two new deploy/systemd/autoforge-acquisition units. Adjust the checkout and venv paths. Verify with systemd-analyze --user verify. A trusted administrator must provide a persistent user manager after logout and reboot. The timer runs every five minutes and catches a missed activation. No timer was installed here. Use either that timer or a supervised serve process. Never run both.

The existing RC1 and proposed A1 draft units call `python -m growth.desk campaigns`. On upgraded registers that command invokes the same scheduler offline. It reports skipped network sources with exit 2. Legacy registers retain Phase 7 behavior. The hourly entry point checks health after each run. For continuous monitoring with the 15-minute stale threshold use the five-minute timer. Keep A1's provider, network and budget gates intact.

The new unit also defaults to local sockets only. Only after explicit feed authorization, an administrator may use a dedicated acquisition worker with approved HTTPS egress, DNS and the feed-only policy. Keep commerce, backups and fulfilment isolated. Never grant credentials to the scheduler for posting or email. No public hosting or network permissions follow from installing these files.

The scheduler uses an exclusive process lock. Each due source reserves its next fetch before I/O. Repeated calls respect the configured interval. Transient failures wait one, two and four intervals and lock for human review on the third failure. Retry-After can lengthen that delay. Authorization failures block immediately. Inspect history, fix permissions or data, then enable NAME. Existing cooldowns survive re-enabling. A crash consumes an attempt. Missed polls coalesce into one current read. Yesterday's and today's elapsed campaign slots are checked against the weekly edition ledger. Older campaigns are skipped. Matched draft copy is unique per channel and recipient across weeks. A changed lesson requires fresh review.

## Registry and review

Register a source with `source NAME rss URL SECONDS 'REUSE EVIDENCE' EXPIRY` or use ocds for a full OCDS release package. Require explicit terms covering commercial monitoring, attribution, permitted fields, access frequency and retention. Store the evidence reference, never personal details. Review before enable. Use a new name for a different feed. The approved interval must be between one hour and seven days. Use only feeds compatible with these limits. No HTML crawling, feed-link traversal, redirects or platform login automation.

A separate owner-protected JSON file named by ACQUISITION_POLICY_FILE must allow the exact credential-free HTTPS URL. Example with deliberate expiry and a reserved hostname follows.

```json
{"feeds":{"https://example.invalid/public/feed.xml":{"expires":0}}}
```

Add token_file inside the source rule only for an authorized read-only bearer API. Restrict all policy and credential files to their service identity. Use independent files for web, feed and dispatch roles. Only public DNS addresses, port 443 and simple paths without queries are supported. Responses must fit 1 MiB and 500 entries. Use stable globally unique IDs with a revision timestamp. For feeds without timestamps only the first observation of an ID is retained. Reuse of an ID across sources represents the same item. Review against the original permitted feed using the reference or SHA-256 of the trimmed source ID. No contact lists or raw descriptions are saved.

The best matching offer gets 45 points per matched phrase plus 25 for explicit intent, capped at 100. Scores of 70 or more are automatically screened in. Check scope, deadlines and rights before using qualify ID DOMAIN or dismiss ID DOMAIN. These classifications never authorize contact. Newer revisions replace the previous assessment. Withdrawn tenders close. Missing items age out of review after 14 days for feeds or seven days for undated tender deadlines. Reports show the current revision at generation time. No procurement bid is submitted.

## Pre-launch and consent

For private review create a separate Fernet key file once in a protected directory. Keep its encrypted backup separate from the register and backup key. Do not print or commit it.

```sh
export ACQUISITION_DATA_FILE="$HOME/autoforge-review/contact.key"
python -c 'from cryptography.fernet import Fernet; import os; open(os.environ["ACQUISITION_DATA_FILE"],"xb").write(Fernet.generate_key())'
python -m growth.prelaunch
```

Visit http://127.0.0.1:8091 privately. The loopback server accepts only example.invalid addresses in rehearsal. Use `python -m growth.prelaunch_check` separately with local Chromium and Playwright. It needs port 8091 free.

Public deployment requires separate approval, licensed content, seller identity, privacy and support notices, TLS, a reviewed production WSGI server, hardened reverse proxy, request timeouts and abuse controls. Never expose the development server. The WSGI callable is growth.prelaunch.application. Specify ACQUISITION_PUBLIC_ORIGIN as the exact HTTPS origin without trailing slash. The independent policy needs a prelaunch object containing origin, expires in Unix seconds and an offers array of explicitly approved IDs. Without both settings there is no authorized public mode. A bundle requires licensed_components containing all of its underlying workbook IDs. Review each licence independently. This field does not publish individual components. The waitlist is separate from the private store. The USD catalogue, processor and payment locks remain unchanged.

Questions have a separate queue. Use inspect enquiry ID and close ID. Escalate sensitive cases privately. Questions never create subscriptions. New opt-ins require the checkbox and remain pending. Use inspect request ID only on a private terminal. Verify address ownership and consent independently before verify ID PROOF_REF. Never infer permission from a form alone. No verification service is installed. Only one active offer subscription is supported per address. The visitor keeps a withdrawal code and can submit it at /withdraw. For lost codes handle verified requests through support using suppress ID. Suppression deletes the encrypted contact and blocks renewed signup. Restore the same key to preserve suppression matching. Unconfirmed requests expire after seven days. Enquiries expire after 30 days.

## External communications

The scheduler only prepares drafts. The operator reviews the exact copy and chooses message ID approved or message ID rejected. Approval alone cannot send. One standalone `python -m growth.operator dispatch ID` also needs a separate, expiring policy entry under messages keyed by that same ID. Never supply a real permit without explicit owner authorization. The adapter checks pause, campaign approval, confirmation, minimum spacing and the permit. It reserves each attempt before transport. Resolve uncertain results against provider records with reconcile ID accepted or cancelled. Never retry blindly.

- Mastodon requires channel mastodon, expires, the exact HTTPS instance url ending in /api/v1/statuses and token_file with only status-write access. Posts use the message ID as the idempotency key. Confirm instance rules and commercial rights first.
- Email requires channel email, expires, authorized host for implicit TLS on port 465, username, password_file, sender, compliant footer and approved HTTPS origin ending in a slash for withdrawal. Confirm the unsubscribe page is reachable before sending. Require sender authentication, opt-in evidence, lawful handling and bounce review. Synthetic addresses are blocked.
- Local limits are one attempt per channel per hour, one social post per day and one email per recipient per week. Apply stricter platform rules before issuing permits. Acceptance means the provider accepted a request. It does not prove delivery. No automatic sender, paid account or publishing job is installed.

## Measurement, backup and recovery

Use report daily or report weekly for the last seven generated periods. Boundaries are Lagos midnight and Monday midnight. On first run the last completed period is summarized. Subsequent recovery covers up to seven missed periods. The dashboard also shows the rolling week, source attempts, operator history, approvals, enquiries and consent state.

Analytics are optional. A 30-day random cookie counts distinct consenting browser IDs per offer. Repeat devices and bots can distort these figures. Conversion measures a waiting-list request after an offer view within the period. No unique-person or sales attribution is inferred. The recommendations require 20 observed browsers and check preview and request rates. They are tests to consider, never forecasts. Synthetic and public events stay separate. Withdrawal removes linked raw events. Aggregate reports remain.

Optionally supply ACQUISITION_STORE on a trusted read-only reporting host for cumulative verified live USD customers, orders, gross cents and checkout conversion at report generation. Use a consistent protected SQLite snapshot. Test receipts, simulations, unresolved cases, refunds and mismatches are excluded. With no snapshot the value is unavailable. No person-level join to visitor records is made.

Use `python -m growth.operator health` for machine-readable alerts and a nonzero exit on stale heartbeat, blocked source, uncertain dispatch, overdue enquiry or stale configured ACQUISITION_BACKUP. Monitor exit failures and missing results independently alongside Agent 1's staff probe. No alert destination is connected.

The A1 register backup path uses the same SQLite register. Its recovery update disables sources and cancels queued communications. For standalone operations supply BACKUP_KEY_FILE as a protected 32-byte key encoded in hexadecimal per [recovery](../RECOVERY.md). Run `python -m growth.operator backup NEW.afb` and retain verified encrypted copies separately. Stop all writers, select a new nonexistent GROWTH_REGISTER path and use `python -m growth.operator restore NEW.afb`. Check integrity, recover the data key, reconcile suppressions since the snapshot and investigate uncertain sends. Reapprove sources and restart only after review. Never overwrite the original database during recovery.
