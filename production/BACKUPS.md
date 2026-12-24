# Product backup and rights record

## Scope

The private owner copy preserves the original Phase 3 branch at abffc46 and the Phase 4 production branch in a Git bundle. The owner folder also includes a source snapshot, the release inventory, converter package versions, PDF font reports, the Debian font copyright file and a copy of the customer review set. Keep the owner archive private. A Git bundle can contain historical files. Never push the private review branch or send the owner copy to a customer.

Each separate customer review ZIP contains one editable original, its converted editable copy, a static PDF and Start here.txt. The five examples contain synthetic DEMO data. They are for acceptance testing only. The review directory is outside the application. It has no role in recovering a paid order.

## Recovery checks

1. Verify the outer SHA256SUMS from a trusted copy before opening the owner archive. Use a fresh private directory. Verify the inner manifest with `sha256sum -c SHA256SUMS` from the owner directory. Keep independent secure storage for the trusted checksums. Digests detect changes but cannot establish who authorized the package.
2. For source recovery, run `git clone -b phase4-production owner/autoforge.bundle restored` from the unpacked parent directory. In the clone run `git fsck --full`, check the recorded revision and verify `git rev-parse origin/phase3-production-review` begins with abffc46. Keep restored review archives separate from any running application.
3. From the customer review directory run `sha256sum -c SHA256SUMS`. Set AUTOFORGE_REVIEW_DIR to the absolute directory and run `python -m unittest test_production_exports.ExportChecks.test_review_bundles -v` from the restored source. The check validates archive contents, editable source, guide, Office structure and PDF integrity. Regeneration uses [the reviewed converter checks](READINESS.md). Preserve existing archives because regenerated ZIP or PDF timestamps can differ.
4. For an authorized customer replacement, Core must check ownership and reopen the delivered order using its retained artifact. Issue a fresh single-use grant and verify identical bytes. Never regenerate from the example set. If the original has expired or been purged, escalate for review. Never infer missing requirements.

These are product backups. No database, account secrets, payment credentials or live customer records belong in them. Refer to the separate Core recovery procedure for operational state.

## Evidence and limits

| Material | Evidence | Distribution status |
|---|---|---|
| Planner master and generated documents | Versioned planner.fods, render.py, requirements.py, previews and tests, retained at abffc46 | Repository provenance recorded. Owner title and redistribution approval pending for every offer. |
| PDF subsets | pdffonts lists embedded subsets of Liberation Sans and Liberation Mono. Debian fonts-liberation 1:2.1.5-3 documents SIL Open Font License 1.1, clause 5, with its document exception. | No font files or installers shipped. Recheck if the export image substitutes fonts. |
| Editable files and instructions | The exact [guide](GUIDE.md) accompanies each ZIP. | Proposed single-business terms only. No licence grant or billing jurisdiction approval asserted. |
| Other Forge products | No authorized source and redistribution record supplied for review. | Excluded pending original version, ownership, dependency terms and per-asset resale rights. |

See the [inventory](INVENTORY.md) for tested versions, per-offer prices and limitations. The checks use LibreOffice on Linux and static file inspection. Native Microsoft Excel and Word are outside the supported scope. No vendor certification is implied.
