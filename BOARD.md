# AutoForge board

Current work is tracked in [CHECKPOINT.md](CHECKPOINT.md). All earlier assignments below are historical.


**Phase 8** — Agent 1 integrates merged production and acquisition modules through PR #19. Native A1 private rehearsal only. Account review and host acceptance pending. See [OCI-A1.md](OCI-A1.md).

**Phase 7** — Agent 2 portfolio (#16) and Agent 3 storefront and acquisition (#17) are integrated on top of #15. Agent 1 verified the combined catalogue, delivery, payment holds and recovery. Preserve the five default holds and coordinate any price, ID or licence changes before rebuilding. Owner review pending. See [ACCEPTANCE.md](ACCEPTANCE.md). Earlier assignments below are historical.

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
|P1 Agent 1|Paystack USD verification|Merchant approval, USD eligibility and separate owner test authorization|Under review, synthetic transport only|

## Phase 3 on integrated main 069996c

- Agent 1 implemented private accounts, offline per-order conversion, recovery and test checkout. See RELEASE.md for verified scope and remaining approval gates.
- Historical review of #9 concluded with replacement #11. Keep a single lease and a single durable artifact. Leave sandbox bundle mode out of private operation.
- Agent 3 storefront journeys from #8 are integrated. Keep the demonstration separate from customer credentials.
- Owner later selected USD and disabled NGN. Existing USD prices retained. Merchant eligibility and provider tests remain pending.

## Phase 4 reconciliation

- Agent 1 reconciled main 3a19e06 including #10 and #11 with #8 through 6f57d32. Agent 3 supplied the sample desk, invoice correction, previews and rehearsal journeys. The default private storefront accepts validated custom fields and customer-owned downloads.
- Agent 2 identified #11 as the replacement for #9. The integrated tree preserves #9 history and adapts its real lease recovery test. Do not merge the superseded #9 separately. Only the #10 worker and #11 export checks are active.
- PR #12 merged at fd7188d. Owner review remains required for provider test authorization, individual merchant eligibility, price files, licensing, intended-host controls and commercial operation.

## Phase 5 technical acceptance

- Main fd7188d includes #12 and incorporates #8. #9 is superseded. No independent merge of either branch.
- Private candidate covers owner-guided setup, per-offer intake and delivery approvals, emergency revocation, profile separation, mTLS monitoring and encrypted rollback.
- OWNER.md is the installation entry point. ACCEPTANCE.md is the activation decision record. Historical checkpoints document earlier states only. Commercial approval is still withheld.

## Owner configuration, 25 December 2026

- Agent 1 owns the private USD checkout policy, stalled-checkout alerts and disposable offline acceptance. Keep checkout closed during Paystack review. Test approval, live activation and public deployment are separate decisions. No paid infrastructure or external communication.
- Agent 2 retains production ownership. Preserve pricing, planner, brief and both billing variants, editable originals and review guides. Confirm provenance of any separate TemplateForge collections, native Office compatibility and owner approval of licence terms before publication.
- Agent 3 retains growth ownership. Preserve the USD prices and the no-send boundary. Three local guide drafts are covered by the offline owner rehearsal. Actual acquisition, public pages, recipient data and support dispatch require separate review and authorization.
- The v1 contracts and production and growth modules are unchanged by the configuration milestone. Use checks/rehearse.py with the matching offline worker. Handover cutoff remains January 8, 2027 Africa/Lagos.

## After the PR #13 merge

Main e08c3ec includes the owner USD policy. Agent 1 added the offline installation check and temporary encrypted restore verification. The default private deployment stays isolated and payment-free. No v1 contract, product or growth interface changed. Agent 2 and Agent 3 can continue using the existing review packages and consent rehearsal. Keep separate TemplateForge provenance, actual provider tests, off-host recovery and commercial rights open until evidence is supplied.

## Phase 6 release coordination

Main 72f6794 includes PR #14. The sole Phase 6 candidate is the core-automation review commit identified in the package manifest. Earlier ZIPs are historical. Agent 1 owns installation, recovery and payment safeguards. No open module PRs were present at synchronization. The latest observed Agent 2 phase4-production b201b49 and Agent 3 growth-engine 6f57d32 tips are ancestors of main. No new agent was launched or contacted.

- Agent 2 review boundary remains the four USD offers, both billing variants and validated conversions. Confirm rights, licence approval, native Office testing and any unavailable separate TemplateForge originals. No production files changed.
- Agent 3 review boundary remains the authenticated customer journey, no-send consent checks and support escalation. Keep messages local and explain any held order without promising a refund. No growth files changed.
- A future merge needs owner review. Independent assessment, Windows validation, host checks and real provider tests are explicitly outstanding. No public release, commercial publication or charge has been authorized.
