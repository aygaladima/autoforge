# Integration board

|Priority and owner|Work and dependency|Acceptance|Status|
|---|---|---|---|
|P0 Agent 1|Foundation from initial main|Nine schemas and valid mock data, invalid inputs rejected|PR #1 merged|
|P0 Agent 2|Production adapter against v1 production_job|Return deliverable for matching job, demonstrate failed quality check and replay safety|Merged and integrated|
|P0 Agent 3|Catalog and campaign adapter against v1 product, service and marketing_campaign|Validate both offer types, reject missing references, no sends|Merged and integrated|
|P1 Agent 1|SQLite workflow after contracts|Simulate verified payment through secure delivery, test retries and access controls|Sandbox merged|
|P2 Agent 1 with 2 and 3|Adapter integration after P0/P1|Clean install, failure recovery, review and owner walkthrough|PR #3 and #4 integrated on 51d5364|
|P1 Agent 1|Local admin and worker monitoring|Viewer denied mutations, operator approves, restart preserves scheduled retry|Sandbox tested|
|P1 Agent 1|Stripe test mode|Verify signatures, amounts and replay handling, then confirm provider delivery|Local fixtures tested, provider confirmation pending|
|P0 Agent 1|Durable requirements and independent worker|Restart, retry, restore, invalid binding and duplicate payment tests|Implemented on core-automation|
|P0 Agent 2 with Agent 1|PR #5 export compatibility|Inspect binary envelope, verify document quality, agree isolated converter budget|PR #5 merged on main, offline exports preserved|
|P0 Agent 3 with Agent 1|PR #6 storefront review|Preserve server-owned customer and fields at final confirmation, replay end-to-end checks|PR #6 merged on main, integrated checkout in #7|
|P1 Agent 1|Paystack NGN verification|Obtain authorized test order at approved price and verify against provider|Synthetic transport only|

## Phase 3 on integrated main 069996c

- Agent 1 implemented private accounts, offline per-order conversion, recovery and test checkout. See RELEASE.md for verified scope and remaining approval gates.
- Agent 2 review PR #9 against the per-order format path. Keep a single lease and a single durable artifact. Leave sandbox bundle mode out of private operation.
- Agent 3 review PR #8 storefront journeys against the current checkout. Keep the demonstration separate from customer credentials.
- Owner permitted USD or NGN. Existing USD prices retained. Merchant eligibility and provider tests remain pending.

## Phase 4 reconciliation

- Agent 1 reconciled main 3a19e06 including #10 and #11 with #8 through 6f57d32. Agent 3 supplied the sample desk, invoice correction, previews and rehearsal journeys. The default private storefront accepts validated custom fields and customer-owned downloads.
- Agent 2 identified #11 as the replacement for #9. The integrated tree preserves #9 history and adapts its real lease recovery test. Do not merge the superseded #9 separately. Only the #10 worker and #11 export checks are active.
- Owner review remains required for integration into main, provider test authorization, individual merchant eligibility, price files, licensing, intended-host controls and commercial operation.
