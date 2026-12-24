# Release inventory · 24 December 2026

**Status — private review only.** All four offers use the existing version 1.0 originals. Prices are proposals in USD, independent of the currency label or billing amount inside a document. No rights or launch approval is implied by a successful test. Quotation and invoice are two variants of one offer.

|ID and version|Proposed price|Default file|Verified review bundle|Evidence and limitations|Distribution and approval|
|---|---:|---|---|---|---|
|pricing-v1 · 1.0|$7|[FODS](planner.fods)|ZIP with FODS, XLSX, [PDF](previews/pricing-v1.pdf) and guide|Six items, 13 formulas, 366.00 sample profit. Excludes overhead and taxes.|Original template, terms pending, hold|
|planner-v1 · 1.0|$12|[FODS](previews/planner-v1.fods)|ZIP with FODS, XLSX, [PDF](previews/planner-v1.pdf) and guide|Matching company, currency and six item labels. Sample amounts remain unchanged. No currency conversion.|Original template, terms pending, hold|
|brief-v1 · 1.0|$9|[FODT](previews/brief-v1.fodt)|ZIP with FODT, DOCX, [PDF](previews/brief-v1.pdf) and guide|Matched title, objective, scope, acceptance and deadline. Fixed sections, no legal drafting.|Original template, terms pending, hold|
|billing-v1 · 1.0|$6|[Quotation](previews/Quotation.fodt) or [invoice](previews/Invoice.fodt) FODT|ZIP with FODT, DOCX, [quotation PDF](previews/quotation.pdf) or [invoice PDF](previews/invoice.pdf) and guide|12 × USD 12.75 = USD 153.00. Custom retry amounts USD 57.38 and 172.76 verified. One item, no taxes, fees or discounts. Editing the document does not recalculate totals.|Original template, terms and jurisdiction review pending, hold|

## Compatibility record

- Python 3.12 on Debian 13 amd64. The independent bundle process requires LibreOffice 26.8.3.1. Tested Debian security packages libreoffice-calc-nogui and libreoffice-writer-nogui at 4:26.8.3.1-0+deb13u1, extracted into a private test prefix. Poppler pdfinfo and pdftotext 26.05.0, pypdf 6.21.4. No cloud conversion. Revalidate after security or font updates. The repository's base container has no converter.
- Calc reopened both XLSX outputs. Checked formula expressions, typed values, cached results, visible sheet, merged headings and workbook contents. On disposable copies after clearing all 13 formula caches, B6 = 30 produced E6 = 105 and E12 = 401. D6 = 2 produced E6 = −40, F6 = −100% and E12 = 256. D6 = 0 produced E6 = −80, blank F6 and E12 = 216.
- Writer reopened all DOCX outputs. Compared paragraph order, text, style references and style sizes with the generated documents. Compared the text of each portrait A4 PDF with the original, reviewed the rendered pages and validated each ZIP and its components through the core artifact checks. The PDF links above preserve Phase 2 previews. Regenerate fresh samples using the current converter for final acceptance.
- Native Excel and Word on Windows and macOS remain untested. Open, edit, save, formula recalculation, print pagination, substituted fonts and round-trip fidelity in those applications are unverified. No mobile office, Google Sheets, Google Docs, accessibility certification or PDF/A claim. Browser tests cover download only.
- Storefront checkout uses limited synthetic choices. Each of the five variants passed review, confirmation, independent processing, matching download, and single-use enforcement. Chromium verified filename and MIME at 375 and 1280 pixels. The worker tests also covered custom API-level fields beyond storefront choices. All three services rejected missing, malformed, mismatched customer, job, offer and changed payload cases before conversion. No preview fallback.

## Rights and approval

The proposed [licence and customer instructions](GUIDE.md) accompany each ZIP. The originals are repository-authored and have no third-party templates added. Embedded subsets identified by pdffonts were Liberation Sans and Noto Sans. Debian fonts-liberation 1:2.1.5-3 and fonts-noto-core 20201225-2 copyright files specify SIL OFL 1.1 with the document exception. No font installers or converter executables ship with the files. Verify the exact final exports and owner rights before distribution.

No legacy archive was available in the workspace, listed owner repositories or connected Drive name search. TemplateForge remains first in line for inspection. Require the original versioned package, editable source, dependency list and redistribution evidence before adding it. Other legacy Forge products and Sponsor Desk remain outside this release. No legacy asset was reconstructed.

See [release gates](READINESS.md) and [operator procedure](README.md). The owner must approve the exact revision, templates, pricing, terms, supported software, billing jurisdictions and sales channels. Agent 1 and Agent 3 should review the integrated mode and storefront claims before any merge.
