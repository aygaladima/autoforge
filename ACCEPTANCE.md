# AutoForge v1.0.0-RC1 · authoritative activation checklist

**Decision — hold commercial activation.** This candidate is suitable for private synthetic rehearsal. Passing tests does not authorize public access, sales, real payments or outbound marketing. The application contains no live payment switch. Every outstanding item needs evidence before a launch decision.

## What the candidate implements

- [x] One worker pipeline with durable requirements, renewable leases, stale-result checks, retries, quality verification and one stored artifact per job.
- [x] Separate customer and staff access, authenticated checkout, owner-level offer approval, automatic fulfilment policy, manual holds and emergency shutdown.
- [x] Server-selected USD amounts, disabled NGN compatibility code, domain-bound Paystack transport with the production credential source locked and isolated Stripe test fixtures.
- [x] Local HTTPS reverse proxy, required staff client certificates, persistent state, worker isolation, health checks, encrypted backups and a standalone status probe.
- [x] Guided setup, restricted host recovery, rollback drill and account-specific controls.

## Private acceptance procedure

See [CHECKPOINT.md](CHECKPOINT.md) for results by revision. Use the final RC1 entry and the package RELEASE.json. Earlier milestone records are historical. Repeat recovery and rollback on the intended host.

Record the source SHA, image IDs, host, operator, time, test output and any exception for every run. See CHECKPOINT.md for the recorded project run. Never add listing checks to discovery totals.

1. Follow [OWNER.md](OWNER.md) and [RELEASE.md](RELEASE.md). Compare package hashes and review browser certificate trust. Start paused and provision a test owner, operator, viewer and two distinct test buyers.
2. Confirm the customer listener denies staff paths and the staff listener rejects browsers without a client certificate. Confirm that only the owner can change intake, automatic delivery, limits and pause. Sign out and recheck session denial.
3. Approve one private offer and hold another. Confirm the held offer cannot be ordered or paid for. Confirm a repeated submission returns the original order. Change the payload and confirm rejection. Use synthetic requirements only.
4. Run the disposable tests in RELEASE.md with the persistent project stopped. Check wrong buyer, wrong amount, currency mismatch, invalid signature, repeated event and repeated download denial. Confirm that a simulated local receipt alone never triggers automatic release.
5. Check XLSX, DOCX, PDF and ZIP, including both billing variants. Compare personalized fields. Stop a worker after a claim, let the lease expire and verify recovery with no resubmission. Confirm an exception needs manual review.
6. Run the status probe from the monitoring host. Confirm that pause, failed jobs, a missed heartbeat, stale backups and loss of connectivity reach the designated human. Never induce failures on the operating database.
7. Follow [RECOVERY.md](RECOVERY.md) and verify a new, isolated restore. Confirm revoked grants, disabled credentials, paused operations and preserved order ownership. Rehearse rollback to the previous safe release. Ensure no payments or fulfilments are duplicated.

## Required sequence

1. Obtain owner merge approval and verify the final merged source tree against the candidate. Record the host, date, image IDs, reviewers and incident contacts. Any changed runtime needs a rebuilt and retested candidate.
2. Complete the private checks above on Windows 11 and the intended Linux host. Have a separate assessor sign off the security and recovery findings. Verify off-host backups, monitoring, restoration without registry access and rollback with unsettled orders.
3. Keep every offer private until the owner approves rights, terms, native-format checks and the price for each. Reconcile the four original offers and five new ZIP offers against growth/PHASE7.md. Run the no-send schedule, repeat after restart, confirm deduplication and withdraw consent.
4. Merchant approval and confirmed USD eligibility come before separate written authorization to test. Use only an isolated provider test account and follow RELEASE.md. Collect provider evidence for checkout, signed callbacks, duplicate and mismatched events, delayed verification, cancellations, partial and full refunds, chargebacks and settlement. Revoke access afterwards.
5. A separate owner-approved release must supply the production credential policy and revalidate transport, callback reachability, reconciliation and holds. Require a new decision for each of live payments, public deployment, customer communications, publication and any expenditure. No permission transfers between these decisions. Record evidence beside every gate below. If any required gate remains open, stay private and paused.

## Mandatory decisions before launch

|Gate|Evidence required|Current decision|
|---|---|---|
|Release and security|Owner-approved merged revision, exact images, verified signatures or trusted inventory, OS and dependency scans, secret-history review, controlled migration and independent security review|Open|
|Hosting|Approved host, resource limits demonstrated, private administration, TLS renewal and revocation, trusted network path, capacity and latency tests, disk encryption, rate limits and incident plan|Open|
|Business and catalogue|Rights and licences for every product, terms, privacy and retention policy, permitted regions, taxes, support channel, delivery promise, refund and dispute procedures|Open|
|Pricing|Reconfirm all nine amounts against growth/PHASE7.md. Review costs before launch. No conversion.|USD approved, NGN off|
|Merchant eligibility|Verify business type, identity, settlement account, USD eligibility and applicable fees with Paystack. Never store identity documents in AutoForge.|Under review|
|Provider sandbox|Separate owner authorization and securely mounted test credentials. Prove hosted checkout, callback authenticity, independent verification, replay handling, reconciliation, refunds and disputes with actual provider test events.|No actual provider tests|
|Recovery|Independent off-host encrypted copies, key custody, tested recovery objectives, lost-host exercise, rollback approval and named responder|Local drills only|
|Monitoring|External receiver and escalation rota, independent uptime and backup alarms, acknowledgement drill and log retention|Probe prepared|
|Automation|Owner-signed list of low-risk offers, reviewed queues and exceptions, cap, customer identity policy, emergency stop and approval for any scheduled operation|Private controls only|
|Commercial mode|Separate release and review of live authorization, secure key injection and incident handling, deployment plan, rollback criteria, budget review and explicit owner authorization for live payments and public exposure|Disabled|
|Promotion|Separate channel and campaign approval, consent evidence and withdrawal enforcement|Disabled|

Keep the additional spending limit at zero. An approval to test is never approval to spend. If a gate fails, keep the affected function disabled. In an active incident pause, revoke access, stop services if necessary, preserve evidence and reconcile the ledger before recovery.
