# Release inventory · 24 December 2026

The [Phase 7 supplement](PORTFOLIO.md) adds three workbook products and two bundles to the four original offers below.

**Status — private review only.** All four offers use the existing version 1.0 originals. Prices are proposals in USD, independent of the currency label or billing amount inside a document. No rights or launch approval is implied by a successful test. Quotation and invoice are two variants of one offer.

|ID and version|Proposed price|Default file|Verified review bundle|Evidence and limitations|Distribution and approval|
|---|---:|---|---|---|---|
|pricing-v1 · 1.0|$7|[FODS](planner.fods)|ZIP with FODS, XLSX, [PDF](previews/pricing-v1.pdf) and guide|Six items, 13 formulas, 366.00 sample profit. Excludes overhead and taxes.|Original template, terms pending, hold|
|planner-v1 · 1.0|$12|[FODS](previews/planner-v1.fods)|ZIP with FODS, XLSX, [PDF](previews/planner-v1.pdf) and guide|Matching company, currency and six item labels. Sample amounts remain unchanged. No currency conversion.|Original template, terms pending, hold|
|brief-v1 · 1.0|$9|[FODT](previews/brief-v1.fodt)|ZIP with FODT, DOCX, [PDF](previews/brief-v1.pdf) and guide|Matched title, objective, scope, acceptance and deadline. Fixed sections, no legal drafting.|Original template, terms pending, hold|
|billing-v1 · 1.0|$6|[Quotation](previews/Quotation.fodt) or [invoice](previews/Invoice.fodt) FODT|ZIP with FODT, DOCX, [quotation PDF](previews/quotation.pdf) or [invoice PDF](previews/invoice.pdf) and guide|12 × USD 12.75 = USD 153.00. Custom test amount USD 57.33 verified. One item, no taxes, fees or discounts. Editing the document does not recalculate totals.|Original template, terms and jurisdiction review pending, hold|

## Private review files

The private customer review set contains pricing-v1.zip, planner-v1.zip, brief-v1.zip, quotation.zip and invoice.zip. All five use synthetic DEMO orders. See [backup and licensing evidence](BACKUPS.md) for provenance, verification and recovery. Keep these archives outside the public checkout. The worker generates each authorized order independently.

**Storefront discrepancy on f43f65c.** The invoice selection inherits Q-017 from the quotation example. The invoice preview uses I-017. The pending Growth revision 3d3b36b corrects the selection before confirmation. Retain that change and recheck the integrated shop before release. Do not rewrite existing authorized orders.

## Compatibility record

- Python 3.12 on Debian 13 amd64. The export child checks LibreOffice 26.8.3.1 before conversion. Tested Debian libreoffice-calc and libreoffice-writer at 4:26.8.3.1-0+deb13u1 in the networkless worker image. Poppler utilities 25.03.0-5+deb13u4, pypdf 6.21.4. No cloud conversion. Revalidate after security or font updates. The repository's base container has no converter.
- Calc reopened both XLSX outputs. Checked formula expressions, typed values, cached results, visible sheet, merged headings and workbook contents. On disposable copies after clearing all 13 formula caches, B6 = 30 produced E6 = 105 and E12 = 401. D6 = 2 produced E6 = −40, F6 = −100% and E12 = 256. D6 = 0 produced E6 = −80, blank F6 and E12 = 216.
- Writer reopened all DOCX outputs. Compared paragraph order, text, style references and style sizes with the generated documents. Compared the text of each portrait A4 PDF with the original, checked page size and validated each ZIP and its components through the core artifact checks. The PDF links above preserve Phase 2 previews. Reviewed rendered pages of all five fresh bundles. Separate stress checks passed for maximum-length W labels, six distinct 14-character items and the maximum quantity and unit price on both billing variants.
- Native Excel and Word on Windows and macOS remain untested. Open, edit, save, formula recalculation, print pagination, substituted fonts and round-trip fidelity in those applications are unverified. No mobile office, Google Sheets, Google Docs, accessibility certification or PDF/A claim. No native Office software was available.
- Storefront checkout uses limited synthetic choices. Each of the five variants passed review, confirmation, independent processing, matching download, and single-use enforcement. Local HTTP checks covered the flat download bytes. The independent worker separately delivered ZIP, PDF and the applicable Office format for each variant through the restricted order and download API. Header checks covered filename, MIME, size and digest. Every ZIP denied a different buyer and rejected grant replay. No commercial format picker is advertised in the demo shop. The worker tests also covered custom API-level fields beyond storefront choices. All three services rejected missing, malformed, mismatched customer, job, offer and changed payload cases before conversion. No preview fallback.

## Rights and approval

The proposed [licence and customer instructions](GUIDE.md) accompany each ZIP. The originals are repository-authored and have no third-party templates added. Embedded subsets identified by pdffonts were Liberation Sans and Liberation Mono. The Debian fonts-liberation 1:2.1.5-3 copyright file specifies SIL OFL 1.1 with the document exception. No font installers or converter executables ship with the files. Verify the exact final exports and owner rights before distribution.

No legacy Forge archive was present in the checkout, mounted library or shared downloads. Only AutoForge matched Forge in the accessible owner repository names. No private archive connector was available. TemplateForge remains first in line for inspection. Require the original versioned package, editable source, dependency list and redistribution evidence before adding it. Other legacy Forge products and Sponsor Desk remain outside this release. No legacy asset was reconstructed.

See [release gates](READINESS.md) and [operator procedure](README.md). The owner must approve the exact revision, templates, pricing, terms, supported software, billing jurisdictions and sales channels. Agent 1 and Agent 3 should review the integrated mode and storefront claims before any merge.
