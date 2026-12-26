# Commercial production on Linux ARM64

## Evidence for the owner and Agent 1

[Native job on 72c593b](https://github.com/aygaladima/autoforge/actions/runs/51916542744/job/160513655460) used GitHub's standard public ARM64 runner. The job built the application and worker images using the Dockerfile, ignore list and ARM lock from [Agent 1's PR #19](https://github.com/aygaladima/autoforge/pull/19) at 0eff44c. Until the lock reaches main the workflow imports only those three files into an ephemeral CI workspace. No cloud tenancy was accessed. This is a Linux ARM64 production check. OCI capacity, cost eligibility, networking, DNS, certificates, failover, real customer traffic and provider integration require separate acceptance.

The worker ran with no network, a read-only root, all capabilities dropped, no privilege escalation, 1.1 CPUs, 3 GiB RAM, 128 processes and a 256 MiB temporary filesystem. The harness rejected missing limits. It queued 30 synthetic orders through Core, verified receipt replay handling, reopened the ledger for fulfilment, redeemed automatic downloads and then recovered all 30 by fresh grants. All service data came from stored snapshots. No paid API, credentials or external conversion service was used. Installation and rebuilds need package sources or an approved offline mirror.

|v1 ID|USD|Checked formats|First ZIP in bytes|
|---|---:|---|---:|
|pricing|7|FODS, XLSX, PDF, ZIP|52,029|
|planner|12|FODS, XLSX, PDF, ZIP|52,244|
|brief|9|FODT, DOCX, PDF, ZIP|40,877|
|billing|6|FODT, DOCX, PDF, ZIP for both quotation and invoice|41,732 / 41,222|
|cash13|12|ZIP|51,902|
|reorder|9|ZIP|50,413|
|followup|8|ZIP|51,152|
|collections|16|ZIP|103,658|
|operations|22|ZIP|154,201|

Append `-v1` to each ID. The first four ZIP sizes vary with content and metadata. The five fixed ZIPs retain their reviewed byte identities and licences. See [inventory](INVENTORY.md), [bundle contents](PORTFOLIO.md) and [support and refund drafts](CUSTOMER-CARE.md).

The container peaked at 143,986,688 bytes including the harness, SQLite, temporary files and converters. Its test database occupied 1,904,640 bytes after recovery. The five fixed ZIPs took 2,187 ms in total on first use and 51 ms on repeat. These sequential timings cover a worker tick and redemption. They exclude checkout, Internet latency, backlogs and client transfer. Use them for regression comparison only. Measure production storage separately with retention, indexes, free pages and encrypted backups included.

The cache is private to each worker process and holds at most five reviewed ZIPs, 411,326 bytes of payload. Only the first build invokes the isolated assembly child. Every hit revalidates order and job fields, currency, amount, format, digest and lease. Core checks the complete archive and binds each new artifact to the paid order and customer. No service data, order records, download grants or personalized files enter the cache. Restart with reviewed images to clear it. Do not use this optimization for variable content. Hold affected offers on mismatch and inspect both images before recovery. Keep original versioned masters for older orders.

## Rehearsal after integration

Use Agent 1's native build and preflight procedure first. The local image must match the checkout. Confirm no payment overlays or secrets are supplied. From the repository root run the disposable check below. It only mounts the check scripts. No real database or activation controls are shared.

```sh
docker run --rm --network none --pull never --read-only --cap-drop ALL \
  --security-opt no-new-privileges --pids-limit 128 --cpus 1.1 --memory 3g \
  --memory-swap 3g --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m \
  -e HOME=/tmp -v "$PWD/checks:/app/checks:ro" autoforge-worker:local \
  python -m checks.portfolio --arm64
```

Read result tuples as SKU, extension, elapsed milliseconds and delivered bytes. The two billing groups are quotation then invoice. The last five tuples are repeat purchases. The check requires native aarch64 and cgroup v2 controls. Do not count a container merely accepting Docker flags as evidence of enforcement.

Runtime requires the reviewed Python 3.12 image, architecture-specific locked wheels, LibreOffice Calc and Writer 26.8.3.1, Poppler, Liberation fonts and libseccomp. Conversion refuses an unreviewed Office version. Requalify after any dependency, image or architecture change. On a separate ARM64 authoring environment use `python -m pip install --only-binary=:all: --require-hashes -r production/workbooks/tools/authoring-arm64.lock` then follow [the master rebuild](PORTFOLIO.md#verification-and-authoring). The native job compared all six rebuilt sheets with the committed cells and formula results, verified one-page proofs and tested edited cash, inventory and invoice cases. No authoring packages are added to the deployed worker. Native Word and Excel remain unverified.

## Agent 3 handoff

From an approved local checkout run `python -m production.samples /path/to/new-private-folder` using a fresh destination outside the repository. Open index.html locally in a compatible browser. The two exercises show how an incoming shipment affects the reorder amount and how a delayed customer receipt affects reserves. The example expects 28 units at USD 2.50 and a USD 120 reserve gap if the receipt slips. These are teaching examples. Use fictional figures only.

The builder reads the current Growth prices, summaries and preview approvals, checks a separate digest allowlist and refuses changed PDFs. It resolves 13 references to eight PDFs with 399,048 total bytes instead of 666,573. The sample folder excludes originals, checkout, customer state and campaign records. It complements the private Growth editorial workflow. No public route, lead capture, tracking or delivery is added. Keep the folder private pending owner approval of sample rights, licence, claims and channels. Never serve paid orders from it.
