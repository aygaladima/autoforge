# AutoForge commercial activation checklist

**Decision — hold commercial activation.** This candidate is suitable for private synthetic rehearsal. Passing tests does not authorize public access, sales, real payments or outbound marketing. The application contains no live payment switch. Every outstanding item needs evidence before a launch decision.

## What the candidate implements

- [x] One worker pipeline with durable requirements, renewable leases, stale-result checks, retries, quality verification and one stored artifact per job.
- [x] Separate customer and staff access, authenticated checkout, owner-level offer approval, automatic fulfilment policy, manual holds and emergency shutdown.
- [x] Server-selected USD amounts, optional separately approved NGN file, test-only Paystack adapter and isolated Stripe test fixtures.
- [x] Local HTTPS reverse proxy, required staff client certificates, persistent state, worker isolation, health checks, encrypted backups and a standalone status probe.
- [x] Guided setup, restricted host recovery, rollback drill and account-specific controls.

## Private acceptance procedure

Final private evidence is in [CHECKPOINT.md](CHECKPOINT.md). The networkless worker passed all 108 tests in one run with no skips. The disposable restore and rollback drills passed.

Record the source SHA, image IDs, host, operator, time, test output and any exception for every run. See CHECKPOINT.md for the recorded project run. Never add listing checks to discovery totals.

1. Follow [OWNER.md](OWNER.md) and [RELEASE.md](RELEASE.md). Compare package hashes and review browser certificate trust. Start paused and provision a test owner, operator, viewer and two distinct test buyers.
2. Confirm the customer listener denies staff paths and the staff listener rejects browsers without a client certificate. Confirm that only the owner can change intake, automatic delivery, limits and pause. Sign out and recheck session denial.
3. Approve one private offer and hold another. Confirm the held offer cannot be ordered or paid for. Confirm a repeated submission returns the original order. Change the payload and confirm rejection. Use synthetic requirements only.
4. Run the disposable tests in RELEASE.md with the persistent project stopped. Check wrong buyer, wrong amount, currency mismatch, invalid signature, repeated event and repeated download denial. Confirm that a simulated local receipt alone never triggers automatic release.
5. Check XLSX, DOCX, PDF and ZIP, including both billing variants. Compare personalized fields. Stop a worker after a claim, let the lease expire and verify recovery with no resubmission. Confirm an exception needs manual review.
6. Run the status probe from the monitoring host. Confirm that pause, failed jobs, a missed heartbeat, stale backups and loss of connectivity reach the designated human. Never induce failures on the operating database.
7. Follow [RECOVERY.md](RECOVERY.md) and verify a new, isolated restore. Confirm revoked grants, disabled credentials, paused operations and preserved order ownership. Rehearse rollback to the previous safe release. Ensure no payments or fulfilments are duplicated.

## Mandatory decisions before launch

|Gate|Evidence required|Current decision|
|---|---|---|
|Release and security|Owner-approved merged revision, exact images, verified signatures or trusted inventory, OS and dependency scans, secret-history review, controlled migration and independent security review|Open|
|Hosting|Approved host, resource limits demonstrated, private administration, TLS renewal and revocation, trusted network path, capacity and latency tests, disk encryption, rate limits and incident plan|Open|
|Business and catalogue|Rights and licences for every product, terms, privacy and retention policy, permitted regions, taxes, support channel, delivery promise, refund and dispute procedures|Open|
|Pricing|Reconfirm offer amounts and platform costs. Supply approved kobo prices only if NGN is selected. Preserve existing USD prices otherwise.|USD test catalogue only|
|Merchant eligibility|Verify business type, identity, settlement account, USD eligibility and applicable fees with Paystack. Never store identity documents in AutoForge.|Unverified|
|Provider sandbox|Separate owner authorization and securely mounted test credentials. Prove hosted checkout, callback authenticity, independent verification, replay handling, reconciliation, refunds and disputes with actual provider test events.|No actual provider tests|
|Recovery|Independent off-host encrypted copies, key custody, tested recovery objectives, lost-host exercise, rollback approval and named responder|Local drills only|
|Monitoring|External receiver and escalation rota, independent uptime and backup alarms, acknowledgement drill and log retention|Probe prepared|
|Automation|Owner-signed list of low-risk offers, reviewed queues and exceptions, cap, customer identity policy, emergency stop and approval for any scheduled operation|Private controls only|
|Commercial mode|Separate engineering and review of live provider and incident handling, deployment plan, rollback criteria, budget review and explicit owner authorization for live payments and public exposure|Disabled|
|Promotion|Separate channel and campaign approval, consent evidence and withdrawal enforcement|Disabled|

Keep the additional spending limit at zero. An approval to test is never approval to spend. If a gate fails, keep the affected function disabled. In an active incident pause, revoke access, stop services if necessary, preserve evidence and reconcile the ledger before recovery.
