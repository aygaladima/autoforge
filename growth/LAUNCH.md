# Launch review · private draft

**Current guide** — [Phase 7 commercial operations](PHASE7.md) supersedes the earlier offer counts and launch procedures below.

These offers were exercised with integrated main fd7188d including Agent 2’s templates and Core's independent worker. The prices below come from production/catalog.json and remain proposals. No market demand, commercial approval, platform eligibility or sales are established. Use the synthetic examples in the combined storefront for review. Guide and Review are integration fixtures only.

## Price and profit planner · USD 7.00

**Search title** — Six-item price and profit planner for small shops

**Short description** — Compare six selling prices and see the gross profit and margin for each item.

A small shop can use one sheet to compare units, unit cost and selling price. The editable sample starts with six stationery products in USD. Each row calculates gross profit and margin. A total sums gross profit across the six rows. Fixed costs, taxes and other overheads need separate consideration. The free calculator can help estimate the sales count needed to cover fixed costs.

**Preview** — Open /offers/pricing-v1 in the combined demo. Inspect production/planner.fods for the baseline. Its example rows include Notebook and Print. Thirteen formulas cover six gross profit values, six margins and the total. The example total is USD 366. This is workbook data only.

**Compatibility and support** — Use a Flat OpenDocument spreadsheet editor such as LibreOffice Calc. Keep an unchanged copy before editing. If the file opens as XML, check the .fods extension and open it from Calc. Verify calculations after editing. No Excel or mobile compatibility claim.

**FAQ** — Why is a margin blank at zero price? Margin divides by price, so the sheet leaves that result blank. Does this calculate net income? No. Deduct overheads separately.

**Draft campaign** — “What happens to your margin when material costs rise? Try a six-item pricing worksheet and compare the results before changing your prices.” Start with a calculator article linking to the preview. Compare attributed views, checkout attempts and verified receipts separately. No external distribution is authorized.

## Service review

|Offer and sample price|Audience and preview|Scope and support|Draft message for owner review|
|---|---|---|---|
|Personalized pricing planner · USD 12|Small retailers, /offers/planner-v1|Choose a currency for six example items in Calc. Labels change without exchange-rate conversion.|Try a six-item worksheet with your preferred currency label.|
|Editable project brief · USD 9|Freelancers, /offers/brief-v1|Choose a sample deadline. Open the .fodt in LibreOffice Writer to review objective, scope, acceptance and deadline.|Review what is included and how the sample project will be accepted.|
|Single-item quotation or invoice · USD 6|Independent sellers, /offers/billing-v1|Choose the document type in the demo. The .fodt shows quantity times unit price. No extra tax, discount or fee calculation.|See a sample quotation with a clear quantity, unit price and total.|

The sample desk uses fixed choices. The integrated customer studio accepts validated custom fields for synthetic testing. The sandbox does not deliver custom work to actual customers. Before release, review real requirements handling, rendering in supported editors, template rights, pricing, provider eligibility, customer policies, access control and fulfilment recovery. Require owner authorization before activating any channel.

## Phase 3 launch decisions · operator review only

Reviewed against main fd7188d and production/READINESS.md. All four proposed prices above match the integrated USD minor-unit catalogue. These are untested pricing proposals. Review support time, provider fees, taxes and payout costs before choosing a margin. No discount, sales target or customer count is implied. The single-item sample invoice total of USD 153.00 is unrelated to its USD 6.00 template service price.

|Audience and draft channel|Useful first step|Related offer and proposed price|Decision signal after approval|
|---|---|---|---|
|Small sellers reading a pricing article|/learn/margin and /tools|pricing-v1 at USD 7|Compare guide and calculator visits, attributed checkouts and paid receipts separately.|
|Shops adapting the six rows|/learn/pricing-currency|planner-v1 at USD 12|Review questions about conversion and item limits before expanding.|
|Independent designers planning a handover|/learn/project-brief|brief-v1 at USD 9|Inspect brief-related enquiries and successful deliveries.|
|Solo suppliers preparing a quote|/learn/quotation-or-invoice|billing-v1 at USD 6|Check confusion between document totals and the purchase amount.|

Keep the editorial drafts private until owner review. Before a pilot, specify the review window, budget and stop criteria. Pause immediately on a wrong amount, unintended contact, disclosure, duplicate charge or incorrect file. Reconcile with Core before resuming. Never infer a conversion lift from the sandbox.

## Proposed customer policies for review

* **Scope and compatibility.** Show the file type, software requirement, editable fields, exclusions, price and currency before confirmation. The template guide recommends Calc and Writer. Other editors are unverified. Explain that currency changes do not convert numbers and Writer totals require manual updates after edits.
* **Delivery and support.** Provide an order reference and private status page. Release files only after trusted payment and quality checks. For an interrupted download, verify ownership and redemption history before any replacement. Do not ask for payment credentials or disclose a download token in support.
* **Corrections and disputes.** Route duplicate charges, inaccurate deliverables, cancellations, refunds and legal complaints to an authorized operator. Preserve relevant records under an approved policy. Never promise an outcome or limit statutory rights. Resolve jurisdiction, contact address, response targets and mandatory disclosures before publishing.
* **Data and marketing.** Explain what is collected and why. Separate order processing from optional marketing. Provide access, correction, withdrawal and deletion channels with a documented retention period and lawful exceptions. No real customer intake until those controls are approved. Review the proposed licence in production/GUIDE.md with the owner before distribution.

## Independent commercial connections and evidence gates

**Decision as of this review — private sandbox only.** None of the following external connections has been activated or verified here. No subscription, provider purchase or publication is authorized by this document.

|Area|Connection or owner decision|Evidence required to proceed|
|---|---|---|
|Hosting and security|Owner-controlled domain, DNS, TLS, private Core and worker, secure secrets and backups|Agent 1 demonstrates authenticated access, cross-customer isolation, abuse limits, rollback and restore. Never forward the demo HTTP server.|
|Service fulfilment|Core transaction, immutable brief, reviewed template revision and restricted artifact storage|Create a service, stop the worker, restart without resupplying fields, validate matching output, reject replay and verify deletion. Independent restart verified in the sandbox. Confirm retention and interrupted session recovery before launch.|
|Orders and money|Agent 1's authorized provider sandbox, for example an eligible hosted checkout or Paystack account|Verify country, currency, fees, payouts and tax requirements. Test signed events, mismatches, duplicates, failed checkout, refunds and reconciliation. Confirm owner approval before any live key.|
|Messaging and support|Verified sender domain with SPF, DKIM and DMARC, approved provider and monitored inbox if email is enabled|Test consent scope, unsubscribe suppression, bounce handling, duplicate prevention, redaction, escalation and stop control with authorized test recipients. Optional marketing stays disabled otherwise.|
|Search and acquisition|Canonical domain, reviewed copy and optionally a verified search console|Replace loopback URLs and exclude fixtures. Validate production sitemap, crawl policy, metadata, internal links and accessibility before enabling indexing. No submission from this branch.|
|Commercial reporting|Trusted Core events, provider settlements and approved accounting records|Reconcile test totals by currency. Separate refunds, costs and disputes. Keep demonstrations out of real reporting. Document privacy basis and retention before analytics.|
|Release authority|Owner and integration review|Approve pricing, licence, customer policies, supported editors and operational responsibilities. Record sign-off on the tested revision and a rollback owner.|

The local Python workflows need no AI subscription or external marketing account. A live provider may have fees. Obtain authorization before making commitments.

## Phase 3 evidence and approval checklist

The current catalogue has one digital product and three services. No price has owner approval on record. Internal Guide and Review fixtures are excluded from the commercial proposal. The following previews are synthetic PDFs for inspection. The demo shop delivers only the editable format in the last column. The integrated private customer studio and API accept per-order conversion requests for PDF, ZIP and either XLSX for spreadsheets or DOCX for documents. Those require the isolated conversion worker. The buyer selects one output. See the [studio format table](MONTH_ONE.md). Never use the demo shop with private accounts or their database.

|Offer|Proposed price|Example to verify|Delivered file|
|---|---:|---|---|
|Price and profit planner|USD 7|[Six rows, gross profit 366.00](../production/previews/pricing-v1.pdf)|.fods|
|Personalized pricing planner|USD 12|[Sample Paper Co, NGN](../production/previews/planner-v1.pdf). The form changes only the label to NGN, GBP, EUR or USD.|.fods|
|Editable project brief|USD 9|[March deadline](../production/previews/brief-v1.pdf). Choose March 1 or April 1, 2027.|.fodt|
|Single-item quotation or invoice|USD 6|[Quotation Q-017](../production/previews/quotation.pdf) or [Invoice I-017](../production/previews/invoice.pdf). Only the document type and corresponding reference and date label change.|.fodt|

**Support copy for review.** Save your download before editing. Open spreadsheets in LibreOffice Calc and documents in Writer. If a margin is blank, check for a zero price. Recalculate invoice totals manually after editing line items. A PDF illustrates a fixed example. Your selected options appear in the editable download. Never enable macros. If the order reference looks wrong, stop and contact the operator with the reference only. See [customer instructions](../production/GUIDE.md) and [compatibility evidence](../production/READINESS.md).

- [x] Match current titles, prices, formats and preview scope to the reviewed templates.
- [x] Exercise all four synthetic purchases and restart all three custom services without resupplying fields.
- [x] Check mobile and desktop delivery, consent withdrawal, draft suppression, support and replay denial.
- [ ] Obtain owner sign-off for each price, licence, customer policy and supported application. Verify current supplier fees and unit economics.
- [ ] Verify production isolation, session loss recovery, retention and restoring private artifacts. Obtain an accessibility review of final pages and samples.
- [ ] Verify merchant eligibility, permitted currencies, real checkout wiring, test settlements, disputes, refunds and receipt reconciliation with authorization.
- [ ] Approve a support contact and escalation coverage. Test any separately authorized messaging provider, suppression and emergency stop. Keep optional marketing off until approved.
- [ ] Approve final public URLs, policies and release revision. Do not index or publish the sandbox.

See [operator controls](CONTROLS.md) and [external integration requirements](CONNECTIONS.md). The checked items describe local evidence only.

## Phase 4 private customer checks

- [x] Verify customer login, catalogue selection, pending order, local provider fixture, independent worker, single-use grant, support and sign-out at 320 and 1280 pixels for all four offers.
- [x] Check the private overlay resolves with read-only assets. Keep the customer site separate from the discovery demo.
- [x] Document [owner onboarding](OWNER.md), campaign stop, source limitations and incident recovery.
- [ ] Verify the default TLS studio, staff handoff and recovery on the intended host. Leave the sample overlay off.
- [x] Recheck the unified worker after PR #11. Invoice I-017 and the four editable defaults match the production inventory.
- [ ] Obtain the outstanding commercial approvals above. Hosted payment, production feeds, external campaigns and publication remain disabled.

## Phase 5 acceptance

Use [owner onboarding](OWNER.md) for the customer studio, [the 30-day plan](MONTH_ONE.md) for approved activation and [controls](CONTROLS.md) for local editorial review.

- [x] Exercise the four selectable outputs for each of five variants on the integrated studio with local provider fixtures and a separate network-disabled worker.
- [x] Check all fixed support topics, escalation, holds and resolution. Verify the disposable TLS customer and staff boundaries.
- [x] Review one guide per offer, manual calendar gating, duplicate protection and reporting.
- [ ] Obtain commercial authorization and complete every pre-activation gate in the 30-day plan. Private checks cannot authorize publication or payment.
