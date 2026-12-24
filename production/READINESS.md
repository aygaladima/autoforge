# Commercial readiness review

**Decision on 24 December 2026 — hold for approval.** See the [Phase 3 inventory](INVENTORY.md) for the current synthetic order evidence. An unchecked item is a release requirement or a claim to exclude until verified. No offer is approved for sale.

## Review assets and compatibility

|Offer and sample|Editable original|Converted file|What to check in the PDF|
|---|---|---|---|
|[Price and profit planner](previews/pricing-v1.pdf)|[FODS](planner.fods)|XLSX|Six items, gross profit 366.00, margin column and instructions|
|[Personalized planner](previews/planner-v1.pdf)|[FODS](previews/planner-v1.fods)|XLSX|Sample Paper Co, NGN and six changed labels. No currency conversion|
|[Project brief](previews/brief-v1.pdf)|[FODT](previews/brief-v1.fodt)|DOCX|Objective, scope, acceptance and 1 March 2027 deadline|
|[Quotation](previews/quotation.pdf)|[FODT](previews/Quotation.fodt)|DOCX|Q-017, valid through 31 January 2027|
|[Invoice](previews/invoice.pdf)|[FODT](previews/Invoice.fodt)|DOCX|I-017, due 31 January 2027|

Both billing variants use 12 × USD 12.75 = USD 153.00. The total is fixed after generation. Changes in Writer or Word require recalculation by the editor. No tax, discounts, fees or legal compliance checks. Each file shows a synthetic DEMO reference. Never deliver a preview as a completed order.

|Format|Verified scope|Open limits|
|---|---|---|
|FODS and FODT|Existing editable masters preserved. LibreOffice 26.8.3.1 on Linux read each source.|Only the flat UTF-8 files use the current storefront delivery contract.|
|XLSX|LibreOffice reopened both exported workbooks. All 13 formulas, row values, cached margins and totals checked. A test copy with B6 changed to 30 and formula caches cleared recalculated E6 to 105 and E12 to 401.|No native Excel, Numbers, mobile or Sheets compatibility claim.|
|DOCX|LibreOffice reopened three exports. Paragraph order, text and style references matched the originals.|No native Word, Pages or Google Docs claim. Font substitution can change pagination.|
|PDF|Each Office conversion rendered to one A4 page. Text matched the source after whitespace normalization. Visually reviewed five rendered pages.|Static preview. No accessibility certification or archival conformance claim.|
|ZIP|Five review packages checked by member name, readback and CRC. Each includes the original, Office copy, PDF and Start here.txt.|Available through the integrated per-order export path. Demo shop listings offer flat files only.|

## Reproduce from repository root

Install the repository requirements in a local Python 3.12 environment. For export checks provide soffice, pdfinfo and pdftotext on PATH. The optional browser check uses Playwright and Chromium. Use a new private output directory each time.

```sh
python -m unittest discover -v
python -m unittest growth.check_listings -v
python -m growth.browser --production-demo
AUTOFORGE_EXPORT_TESTS=1 python -m unittest test_production_exports test_production_delivery -v
python -m production.review ../review-samples
AUTOFORGE_REVIEW_DIR=../review-samples python -m unittest test_production_exports.ExportChecks.test_review_bundles -v
```

The review command creates synthetic packages and a checksum manifest. The final command checks those packages against the source previews and guide. Check the five ZIPs against the table and compare the PDFs visually before accepting a converter update. The default test run skips two external converter tests and the private archive check unless their inputs are enabled. PDF timestamps and ZIP metadata can vary between runs. Compare the content and approved source revision. A rejected export must go to operator review. Resolve converter errors, restore verified originals or correct the binding through core before retry. Never substitute a sample, patch a total by hand for delivery or disable a quality check.

## Launch checklist

### Agent 2 and product owner

- [x] Preserve editable sources and the customer guide separately from the owner repository.
- [x] Confirm preview scope, document labels, calculation examples, ZIP inventory and rejection of changed formulas or document text.
- [x] Check the merged storefront on desktop and mobile using synthetic orders.
- [ ] Have the owner approve each template, proposed price, currency, distribution territory and final customer licence. Remove review language only after approval.
- [ ] Record redistribution rights for source materials, embedded font subsets, artwork and bundled dependencies. No converters or third-party programs are included in the ZIPs. Require a versioned source, provenance and licence for each legacy archive before use.
- [x] Pin the reviewed LibreOffice runtime version. Test long valid labels, loss and zero-price cases. Exclude native Microsoft Office support pending testing.
- [ ] Agent 1 should lock the deployment image and fonts after security review. Requalify updates before changing the approved runtime version.
- [ ] Review tax and invoice requirements per market, accessibility, support, file replacement and refund terms. Approve or restrict billing use by jurisdiction.

### Agent 1 integration and operations

- [x] Confirm three independent worker processes cannot approve missing or wrong-order service snapshots. Confirm wrong customer and offer fail before conversion.
- [x] Recover persisted service requirements after worker loss without resubmission. Verify exact orders and reject missing, malformed, mismatched and changed snapshots before conversion.
- [x] Run conversion outside the SQLite transaction in a restricted, resource-limited, offline process. Pass only approved jobs to production.exports.package. No untrusted Office inputs. Store the first verified bundle once per job. Check file digest, size, format, buyer, order and job at delivery. Confirm idempotent storage and retrieval after interruption.
- [x] Verify authenticated commercial downloads, digest, attachment headers, wrong-buyer denial and single-use ZIP grants.
- [ ] Review expiry, wrong-order denial, cleanup after failure and restricted backups on the intended host. Exercise deletion and restore under the approved retention policy.
- [ ] Verify clean image build, all worker tests, review queue, monitoring and rollback on the approved integrated revision. Record review and owner sign-off.

### Agent 3 and owner release

- [ ] Keep the storefront description aligned with the actual download. Do not advertise binary delivery before integration. Confirm sample labels, price and limitations on desktop and mobile.
- [ ] Approve privacy, support, refund, payment and fulfilment policies. Complete independent payment-provider and order reconciliation checks under separate authorization.
- [ ] Record explicit owner approval for the exact release revision, offers, delivery formats, channels and launch date. Publication and transactions remain disabled during review.
