# Hosting fallback decision · Issue 23 · 27 December 2026

**28 December update** — The owner reports an existing promotional A2. Use [the A2 gates](OCI-A2-TRIAL.md) for that host. The following A1 decision is historical.

**Keep OCI A1 primary and paused. No verified full commercial host at $0.** The strongest fallback for private qualification is a dedicated, already operating Linux machine under owner control, with sufficient unused capacity and written permission for the intended use. No such second machine has been confirmed. Use only if power, disk, backups, network, administration and software licences add exactly $0. Otherwise keep the release offline. A test runner or a sleeping laptop cannot provide unattended service.

Frankfurt capacity failed at 2 OCPU / 12 GB across three domains and at 1 / 6 in two. AD-3 throttled the smaller request. No instance was accepted. This is owner-reported evidence from [#23](https://github.com/aygaladima/autoforge/issues/23). Leave the VCN, subnet, gateway, route, security list and Cloud Shell SSH key alone. No capacity polling, provisioning or upgrade. Do not rerun the OCI guide until the owner releases the hold. The handover on January 8, 2027 Africa/Lagos is independent of runtime.

## Selection evidence

Reviewed official source repositories on 2026-12-27. Direct vendor documentation sites returned network 403s here. Links below point to specific vendor source snapshots or the indicated unverified reference. No signup, card, API call to a tenancy, cloud deployment, real traffic, price guarantee or uptime SLA was tested. A recurring free allowance is subject to future terms and capacity. It is different from a time-limited signup credit.

| Candidate | Compute, schedules and service continuity | Data, monitoring, portability and decision |
|---|---|---|
|Existing private Linux server|Dedicated 1 CPU / 6 GiB target below. Linux cgroup v2, local disk, clock, reboot support and an independent operator required. No vendor runtime deadline. Power loss or disk failure ends availability.|Local SQLite, authenticated downloads, explicit retention, off-host encrypted backups and health probes. Owner must confirm Nigerian business use, location, data transfer, provider terms and no incremental costs. No new card or subscription required for the software. **Only private rehearsal proposed.**|
|Frankfurt A1 and possible E2 micro|Preserve approved A1 2/12 design. The new 1/6 envelope is an engineering target only. A 1 GiB micro would be below even the isolated worker budget. No verified quota, CPU entitlement, free bandwidth, storage allowance, idle reclamation protection or capacity. No assumption of eligibility based on registration.|Owner must recheck [Oracle terms and current limits](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) when authorized. That page was inaccessible. No upgrade, new verification hold, paid address, managed backup or network service. Retain existing private configuration. **Paused.**|
|Cloudflare Workers Free with Cron, D1 and R2|100,000 requests/day, 128 MB per isolate, 10 ms CPU per free HTTP or cron invocation, five triggers. Cron wall limit 15 minutes does not expand CPU time. UTC schedule changes can miss runs. Workers Logs and D1 metrics require review. No resident Linux process. Containers require Workers Paid from $5/month.|D1 Free 5M rows read and 100k written/day, 500 MB/database, 5 GB/account, 2 MB row, seven days Time Travel. R2 Standard 10 GB-month, 1M class A and 10M class B operations per month, free internet egress. Subscription checkout and paid overage risk. Private objects require authenticated access and lifecycle rules. No guaranteed indefinite retention or independent backup. **Reject** as a full runtime. A static front end alone leaves orders unfulfilled.|
|Supabase Free Postgres, Storage, Cron and Edge Functions|Two active projects, shared CPU and 500 MB DB RAM. Function limit 256 MB, 2 CPU seconds, 150 s wall, 500k invocations/month. Inactivity pause after one week. Postgres Cron has job history, recommends at most eight concurrent jobs and ten minutes per run. No catch-up guarantee across suspension.|500 MB DB, 1 GB files, 5 GB egress and a separate 5 GB cached allowance. One day API/DB log retention. Private buckets use RLS. Export database and objects separately. DB backups omit file bytes. No independent free backup or object TTL guarantee assumed. Postgres migration would require replacing ledger transactions, local file access and recovery logic. **Reject** for production.|
|Azure Container Apps Consumption jobs|Linux containers could run native tools subject to compatibility tests. UTC cron or events, minimum example size 0.25 CPU / 0.5 GiB. Configurable replica timeout, e.g. 1,800 s. Jobs have no ingress, charge active execution, stop when finished and require separate request handling. Monitor execution history and missed slots.|Monthly grants per subscription of 180,000 vCPU-s and 360,000 GiB-s, 2M app requests. Local replica files expire on termination. Persistent storage, logs, registry and egress require separate pricing. Shared network SQLite is unsupported here. **Reject** because continued use requires upgrade and paid overages have no absolute spending cap.|
|GitHub Pages and Actions|Pages expressly excludes free hosting for online businesses or e-commerce. CI is for verification only.|No customer state, artifacts, background jobs, production schedules or permanent endpoint on GitHub.|

### Terms, geography and billing gates

- [Workers limits](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/workers/platform/limits.mdx), [pricing](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/workers/platform/pricing.mdx), [cron](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/workers/configuration/cron-triggers.mdx), [Containers](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/containers/platform/pricing.mdx), [D1 limits](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/d1/platform/limits.mdx), [D1 pricing](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/partials/workers/d1-pricing.mdx), [R2 subscription](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/r2/get-started/index.mdx) and [R2 rates](https://github.com/cloudflare/cloudflare-docs/blob/f49b5fc508f04a2397764b2a5e27b3d723f01464/src/content/docs/r2/pricing.mdx). Free Workers can reject over-quota requests. That is no billing protection for R2. Nigerian signup, card requirements and permission for this commercial use remain unverified. No R2 subscription.
- [Supabase terms v5](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/www/data/legal/terms/v5.mdx) describe professional and business use subject to restrictions, sanctions checks and payment validation. No confirmation of this Nigerian owner's eligibility. [Plan data](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/packages/shared-data/plans.ts), [comparison](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/packages/shared-data/pricing.ts), [quotas](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/docs/content/guides/platform/billing-on-supabase.mdx), [billing FAQ](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/docs/content/guides/platform/billing-faq.mdx), [functions](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/docs/content/guides/functions/limits.mdx), [cron](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/docs/content/guides/cron.mdx), [backups](https://github.com/supabase/supabase/blob/c1d2de3e5e6f06f0c89d7a2690158b8ae4cb13ec/apps/docs/content/guides/platform/backups.mdx). Free overuse can restrict service. Paid plans require payment details. No guarantee of cardless registration.
- Microsoft documents [signup credit and upgrade](https://github.com/MicrosoftDocs/azure-docs/blob/2b343c0d3a7f0d91e6e4794313f8c995ea1a18b2/articles/cost-management-billing/manage/avoid-charges-free-account.md), [spending limits](https://github.com/MicrosoftDocs/azure-docs/blob/2b343c0d3a7f0d91e6e4794313f8c995ea1a18b2/articles/cost-management-billing/manage/spending-limit.md), [jobs](https://github.com/MicrosoftDocs/azure-docs/blob/2b343c0d3a7f0d91e6e4794313f8c995ea1a18b2/articles/container-apps/jobs.md), [billing](https://github.com/MicrosoftDocs/azure-docs/blob/2b343c0d3a7f0d91e6e4794313f8c995ea1a18b2/articles/container-apps/billing.md) and [storage](https://github.com/MicrosoftDocs/azure-docs/blob/2b343c0d3a7f0d91e6e4794313f8c995ea1a18b2/articles/container-apps/storage-mounts.md). $200 for 30 days and selected 12-month benefits are temporary. Subscription stops at credit depletion or expiry without upgrade. Do not supply a payment method. Nigerian access and specific commercial terms were not established.
- [GitHub Pages restrictions](https://github.com/github/docs/blob/4810584fb4e8cbac9a162cda0bdcad0b35de0dea/content/pages/getting-started-with-github-pages/github-pages-limits.md) rule it out regardless of country or capacity. Unverified commercial rights, card obligations, or inability to cap billing disqualify any candidate. No accepted account terms are inferred.

## Workload and resources

Cost illustration only. No traffic, revenue, customer or payment assumptions are verified. At zero orders an always-running whole 1 CPU / 6 GiB reservation over 30 days is 2,592,000 CPU-seconds and 15,552,000 GiB-seconds. These are ceilings, not usage measurements or a vendor bill. A five-minute poll is 8,640 ticks in that month. A free request quota cannot cover native runtime by itself.

For an illustrative 10 orders/day over 30 days at 1 MiB per order, 2 downloads each and 60 seconds of 1 CPU / 2 GiB conversion per order, plan for 300 MiB added, 600 MiB outbound and 18,000 CPU-s / 36,000 GiB-s conversion. At the 8 MiB default cap this rises to 2,400 MiB added and 4,800 MiB outbound before retries, site traffic or backups. Four full copies of 300 MiB add 1,200 MiB before metadata. Quotas do not reset retained bytes. The 256 MiB temporary recovery workspace can fill before even the illustrative month. Stop intake well before the measured restore workspace or disk limit. Demonstrate a larger reviewed backup workspace before scaling. Any extra bill, including fees, electricity, DNS, TLS, monitoring or operator costs, blocks activation.

The existing Python 3.12 application uses a writable local SQLite volume, snapshots, authenticated grants, UTC limits and an isolated Linux worker. Keep one writer deployment. The worker needs the reviewed LibreOffice version, fonts, Poppler, libseccomp, private temporary files and subprocesses. A conversion can take 300 seconds, with renewable 120-second claims, up to three attempts, exponential delays and fenced commits. XML, ZIP and Office validation and file digests must pass. No browser, edge JS or free SQL cron substitutes for a converter. Keep all six formats. No conversion failure may become a different product.

|Compact private test|CPU ceiling|Memory ceiling|
|---|---:|---:|
|TLS proxy|0.10|192 MiB|
|API|0.20|768 MiB|
|Single worker|0.60|2,048 MiB|
|Optional offline acquisition|0.10|384 MiB|

Total 1.00 CPU and 3,392 MiB, leaving 2,752 MiB of a 6 GiB test budget for the OS, Docker and other overhead. No dedicated CPU reserve. Run backups and builds separately. This is a per-container qualification on a larger runner, not a physical 1/6 host benchmark or a change to A1.

## Private rehearsal procedure

Use only a separate authorized, already available and patched native Linux host, Docker Engine 28+ with Compose v2, enforced cgroup v2 CPU, memory, swap and PID limits, local encrypted disk with adequate space for builds, Python 3.12 and OpenSSL. Do not install on the primary or touch a running project's image tags. Keep the root-owned reviewed checkout in /opt/autoforge. No real contacts, orders, payment keys or cloud credentials. Use a clean shell without any application environment variables. Obtain the exact review SHA from the owner-approved PR. Check out that revision in the existing repository before building. Cold builds require trusted image, Debian and Python registries. Review OS vulnerabilities and package licences before any persistent deployment.

Run each stage only after the previous stage passes. The test needs free loopback ports 8443 and 9443. It creates disposable TLS keys, simulated users and a randomly named Compose project, and removes its test volume at exit. The systemd units are checked for syntax only.

```sh
cd /opt/autoforge
git status --short
git rev-parse HEAD
python3 -m venv /tmp/forge-qualification
. /tmp/forge-qualification/bin/activate
arch=$(dpkg --print-architecture)
python -m pip install --only-binary=:all: --require-hashes -r "requirements-linux-$arch.lock"
docker pull "$(awk '/image: nginx:/{print $2}' compose.private.yaml)"
docker build -t autoforge-sandbox:local .
docker build -f Dockerfile.worker -t autoforge-worker:local .
python3 -m unittest checks.test_compact
systemd-analyze verify deploy/compact/*.service deploy/compact/*.timer
bash checks/compact-smoke.sh
python3 checks/compact.py
```

The last command checks native image source hashes, the combined configuration and private profile. Inside the networkless worker it verifies actual CPU, memory, swap, process and temp storage limits before any orders. The API and edge limits are checked in rendered Compose. It runs the 30-order matrix, reopens the ledger and checks artifact hashes, then runs the separate HTTPS exercise. Missing limits, wrong revision, broken formats, unavailable capacity or failed health are stop conditions. The credential-free synthetic checkout fixture uses signed in-memory responses and replay, never an actual Paystack transaction.

### Optional independent local acquisition

This is a deliberately finite rehearsal. After explicit owner permission only, on the dedicated host use a fresh volume. Stop if it already exists. Do not enable the A1 or user acquisition timers on the same register. The operator must own the trusted code, images and Docker daemon. Docker privileges are effectively root access.

```sh
cd /opt/autoforge
sudo docker volume create autoforge-compact-fixtures
sudo deploy/compact/run.sh prepare --approve-fixtures
sudo install -m 0644 deploy/compact/*.service deploy/compact/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now autoforge-rehearsal.timer
sudo systemctl list-timers autoforge-rehearsal.timer
sudo journalctl -u autoforge-rehearsal.service
```

The local timer survives logout and starts after reboot with Docker enabled. Each event launches a fresh unprivileged, read-only, networkless container with no order volume. It accepts a single synthetic feed, a single local editorial approval, weekly deduplication and a one-hour source interval. Consent and withdrawal remain enforced. No scraping, publishing, transport, commerce or authentication credentials are mounted. Events use a lock and durable SQLite reservation before work. Twelve attempts maximum, five minutes apart, expire in 24 hours. A crash spends a slot. A held tick creates no draft. The script refuses missing or ambiguous state, foreign sources, order tables, low disk, an oversized register or unenforced limits. Polling still consumes host resources until stopped. Inspect the journal for failures or absent runs. End the timer at the first expired budget or failed check. A missed run need not be recovered. A new rehearsal requires new approval. To stop:

```sh
sudo systemctl disable --now autoforge-rehearsal.timer
sudo systemctl stop autoforge-rehearsal.service
sudo /opt/autoforge/deploy/compact/run.sh stop
```

A stop cannot recall in-flight work. Verify no running container and inspect the register if interrupted. Do not reset the counter or silently extend authorization. The timer does not run orders or open customer access. The existing native private API and worker remain the only full service path. An attended qualification is not authorization to run that service continuously. No laptop, Codex, external AI or hosted CI process is required for the Linux timer.

## Security, export and rollback

|Failure or threat|Required response|
|---|---|
|Concurrent writer or network partition|Fence the old host and disable all timers before recovery. No proof of fencing means no promotion. SQLite claims fence only one ledger. A copied ledger cannot coordinate two hosts.|
|Replay, timeout or wrong buyer|Keep provider, amount, currency, customer and order checks. Require fresh grants. Inspect failed claims and disputes. Do not retry ambiguous provider attempts or downgrade output.|
|Secrets, malicious documents or disclosure|No shared customer or staff port. Keep loopback HTTPS, staff mTLS, MFA, existing rate limits, read-only containers and offline conversion. Use encrypted key escrow and trusted local templates. Protect the Docker socket.|
|Resource exhaustion or cost drift|Withhold credentials and public ingress. Stop intake before disk or backup headroom runs low. Halt on quota uncertainty. Container ceilings are not billing controls. No automatic failover, external API fallback, paid overflow or synthetic uptime traffic.|
|Suppression loss or register replay|Keep the commerce and acquisition databases separate. Never promote the disposable fixture register. Restore paused from independently authenticated archives and reconcile later withdrawals before approval.|

For an authorized migration only, use [the existing recovery procedure](RECOVERY.md) and [matching host commands](OCI-A1.md). This checklist does not authorize any OCI action.

- [ ] Verify the permitted host, matching architecture and exact Git SHA, native image IDs, off-host keys and trusted certificates. Stop all acquisition timers. Pause intake, settle active work, stop the old writers and preserve the original volume. Disable restart on the retired host.
- [ ] Export via the existing encrypted vault backup and verify commands. Back up the independent growth register and suppression history separately. Keep a second verified copy on existing independent media and keys elsewhere. Never export raw live SQLite files or copy queued mail into a fresh register.
- [ ] Restore into unused paths only. Require paused state, disabled identities, expired grants and revoked automatic approvals. Check ledger counts, snapshot bindings, outstanding claims, payment cases and file digests against the original. Reconcile post-snapshot events and suppressions. Recover owner identity out of band.
- [ ] Rehearse recovery and authenticated downloads with synthetic data. For rollback, isolate the replacement before restoring the prior matched release and state. Never merge two independently processed ledgers. Review deltas before any resumption. Use [ACCEPTANCE.md](ACCEPTANCE.md) for separate decisions about payments, publication, promotion, licensing and budget.

## Evidence and acceptance

- Merged baseline 5d91f052c844489dea5628c6cd9c0df44b765e06. Discovery ran 164 cases, 159 passed and five optional cases skipped. The separate listing check passed 14 cases.
- With the fallback tests, discovery ran 169 cases, 164 passed and five skipped. All five conditional tests passed separately in the networkless AMD64 worker toolchain with the eb76e34 source mounted read-only. This included real lease expiry, restart without resubmission, automatic delivery, bundle verification and Office conversion. The subsequent guard and timer changes affect only the rehearsal tooling. The separate nine-offer synthetic exercise recorded zero sends. Encrypted backup and isolated restoration passed. Do not sum overlapping suites.
- The local Docker engine accepted limit flags yet exposed four CPUs, 16 GiB and no PID ceiling. Reject it as compact evidence. The first combined ARM run failed and its detailed log was inaccessible. Unit validation found a missing installation-path dependency and the service now invokes Bash explicitly. On the next run the scheduler correctly rejected 32 MiB of test space. The smoke test now supplies a 320 MiB temporary filesystem while retaining the 256 MiB free-space guard and 384 MiB memory ceiling. Require green results on the **current PR head** in [PR #24 checks](https://github.com/aygaladima/autoforge/pull/24/checks), including the compact resource assertions, private TLS exercise, default ARM qualification and five scheduler tests. The native job reports measured compact resources in its notice.
- Real processes, SQLite, file validators, synthetic scheduled fixture polling, isolation controls and private TLS are exercised. Provider replies, account details, traffic and quota boundary cases are fixtures. No persistent system timer was enabled. No tenancy, card, capacity, customer, real feed, delivery channel, independent backup host, full host reboot or business eligibility was tested. No grant of commercial rights, uptime or third-party pricing is implied.
