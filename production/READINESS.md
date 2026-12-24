# Commercial readiness review

**Decision on 24 December 2026 — hold for approval.** Evidence below covers synthetic orders. An unchecked item is a release requirement or a claim to exclude until verified. No offer is approved for sale.

See the [current release inventory](INVENTORY.md) for the four offers, observed results, rights and open compatibility claims.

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
|FODS and FODT|Existing editable masters preserved. LibreOffice 26.8.3.1 on Linux read each source.|Flat files remain the storefront default.|
|XLSX|LibreOffice reopened both exported workbooks. All 13 formulas, row values, cached margins and totals checked. A test copy with B6 changed to 30 and formula caches cleared recalculated E6 to 105 and E12 to 401.|No native Excel, Numbers, mobile or Sheets compatibility claim.|
|DOCX|LibreOffice reopened three exports. Paragraph order, text and style references matched the originals.|No native Word, Pages or Google Docs claim. Font substitution can change pagination.|
|PDF|Each Office conversion rendered to one A4 page. Text matched the source after whitespace normalization. Visually reviewed five rendered pages.|Static preview. No accessibility certification or archival conformance claim.|
|ZIP|Five review packages checked by member name, readback and CRC. Each includes the original, Office copy, PDF and Start here.txt.|Automatic ZIP delivery requires a separate review database and pinned converter.|

## Reproduce from repository root

Install the repository requirements in a local Python 3.12 environment. For export checks provide soffice, pdfinfo and pdftotext on PATH. The optional browser check uses Playwright and Chromium. Use a new private output directory each time.

```sh
python -m unittest discover -v
python -m unittest growth.check_listings -v
python -m growth.browser --production-demo
AUTOFORGE_EXPORT_TESTS=1 python -m unittest test_production_exports -v
python -m production.review ../review-samples
```

The last command creates only synthetic packages. Check the five ZIPs against the table and compare the PDFs visually before accepting a converter update. The default run skips external converter and real-time lease tests. Follow [the operator procedure](README.md) for the full run. PDF timestamps and ZIP metadata can vary between runs. Compare the content and approved source revision. A rejected export must go to operator review. Resolve converter errors, restore verified originals or correct the binding through core before retry. Never substitute a sample, patch a total by hand for delivery or disable a quality check.

## Launch checklist

### Agent 2 and product owner

- [x] Preserve editable sources and the customer guide separately from the owner repository.
- [x] Confirm preview scope, document labels, calculation examples, ZIP inventory and rejection of changed formulas or document text.
- [x] Check the merged storefront on desktop and mobile using synthetic orders.
- [ ] Have the owner approve each template, proposed price, currency, distribution territory and final customer licence. Remove review language only after approval.
- [ ] Record redistribution rights for source materials, embedded font subsets, artwork and bundled dependencies. No converters or third-party programs are included in the ZIPs. Require a versioned source, provenance and licence for each legacy archive before use.
- [x] Pin the review converter and test long labels, reference lengths, loss and zero-price cases. Native Office support is excluded from verified claims.
- [ ] Pin the deployment image, converter package revision and fonts. Run compatibility checks on every approved target platform.
- [ ] Review tax and invoice requirements per market, accessibility, support, file replacement and refund terms. Approve or restrict billing use by jurisdiction.

### Agent 1 integration and operations

- [x] Confirm three independent worker processes cannot approve missing or wrong-order service snapshots. Confirm wrong customer and offer fail before conversion.
- [x] Recover all five variants on a replacement worker after real claim expiry. Check the original bytes without resupplying requirements. Missing, malformed, altered and mismatched snapshots produce zero artifacts.
- [x] Exercise conversion outside the write transaction, verify original bytes and binary envelope, and accept the stored bundle through a single-use session download.
- [ ] Isolate the converter from network and other jobs at OS level, cap memory, handle interrupted child cleanup, monitor long conversions and verify the artifact retention policy.
- [ ] Verify authenticated binary downloads, expiry, single use, wrong-order denial, integrity checks, cleanup after failure and restricted backups. Exercise deletion and restore under the approved retention policy.
- [ ] Verify clean image build, all worker tests, review queue, monitoring and rollback on the approved integrated revision. Record review and owner sign-off.

### Agent 3 and owner release

- [x] Verify the review storefront, confirmation, delivery extension and download type using synthetic orders. Production promotion remains disabled.
- [ ] Approve privacy, support, refund, payment and fulfilment policies. Complete independent payment-provider and order reconciliation checks under separate authorization.
- [ ] Record explicit owner approval for the exact release revision, offers, delivery formats, channels and launch date. Publication and transactions remain disabled during review.
