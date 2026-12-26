# AutoForge acquisition · owner runbook

**Current guide** — [Phase 7 commercial operations](PHASE7.md) supersedes the earlier offer counts and launch procedures below.

**Private review only.** USD prices are unchanged. Paystack is under review and off. No public checkout, hosted advertising, live email, automatic posting, paid tools or background schedules. Start the 30-day measurement clock only after separate commercial activation. This runbook and the local commands need no ChatGPT or Codex subscription.

## First-time buyer review

The private studio starts with a sign-in screen. A stranger cannot assess value there. Use the four existing discovery pages for private review and prepare only their approved content for a future public site. Keep credentials and ordering on the protected origin. No customer interviews or live conversion experiments have been conducted.

The two planners previously looked interchangeable. The revised pages explain what is prefilled. USD pricing precedes the sample, so an invoice total is less likely to look like a purchase price. Each page explains the example, software requirement and limits before confirmation. Show the seller identity, approved licence, refund terms, support address, tax treatment and applicable response hours before commercial checkout. Do not claim worldwide payment acceptance, native Office compatibility, local tax compliance or instant fulfilment.

|Buyer signal to look for|Landing page and price|Demonstration and next step|
|---|---|---|
|Small retailer asking how to set a price before restocking|/offers/pricing-v1 · USD 7|Use /learn/margin and /tools/price. Show gross profit on a notebook and compare the result to the PDF.|
|Maker preparing a six-product collection who wants a named sheet|/offers/planner-v1 · USD 12|Use /learn/pricing-currency. Compare batch and unit costs. Explain that names and a currency label are prefilled, while costs remain editable.|
|Designer negotiating deliverables with a client before a project starts|/offers/brief-v1 · USD 9|Use /learn/project-brief. Compare vague scope with a measurable print proof and a deadline.|
|Independent supplier asking whether to quote or invoice one line item|/offers/billing-v1 · USD 6|Use /learn/quotation-or-invoice. Compare Q-017 and I-017. USD 153 is the example order total. The service creates one document per order.|

These are targeting hypotheses. Treat public questions as editorial research. Never extract contact details or imply a relationship. The demo delivers editable originals only. The private studio also supports one Office conversion, static PDF or ZIP per order. See [format and bundle limits](MONTH_ONE.md).

## First setup and weekly operation

Extract the owner kit privately. In its root verify the supplied checksums against a trusted copy. Use a Linux x86-64 machine with Python 3.12, venv and sha256sum. In one shell run the following once. Keep the new operator directory outside source.

```sh
umask 077
sha256sum -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
cd source
python -m pip install --no-index --find-links=../wheels --require-hashes -r requirements-linux-amd64.lock
python -m growth.desk check
mkdir -m 700 "$HOME/autoforge-review"
export GROWTH_REGISTER="$HOME/autoforge-review/register.sqlite"
python -m growth.outreach init
python -m growth.acquisition build "$HOME/autoforge-review/first"
python -m growth.calendar_review set --campaign pricing-v1 --weekday 0 --hour 9
python -m growth.calendar_review set --campaign planner-v1 --weekday 1 --hour 9
python -m growth.calendar_review set --campaign brief-v1 --weekday 2 --hour 9
python -m growth.calendar_review set --campaign billing-v1 --weekday 3 --hour 9
```

On return, activate the same virtual environment from the kit root, enter source and export the same absolute GROWTH_REGISTER. Do not reinitialize it. Keep a private backup including suppression history. Open first/INDEX.md to review drafts and five PDFs. Build only into a fresh directory. Run `python -m growth.web` for the local preview at `http://127.0.0.1:8090`. Use Guides, Calculator and the offer pages. Stop with Ctrl+C. This disposable demo cannot collect revenue.

The calendar uses Monday through Thursday at 09:00 Africa/Lagos. The operator invokes the following only for a locally approved rehearsal. Substitute the reviewed offer for that day. Inspect all stored approvals first because start reopens every previously approved campaign.

```sh
python -m growth.calendar_review report
python -m growth.outreach approve --campaign pricing-v1
python -m growth.outreach start
python -m growth.intake < growth/notices.json
python -m growth.desk campaigns
python -m growth.outreach review
python -m growth.outreach pause --campaign pricing-v1
python -m growth.outreach stop
python -m growth.outreach audit
```

**Emergency stop:** run `python -m growth.outreach stop` immediately. It cancels pending review drafts and disables referral attribution and future campaign batches. It cannot recall exported files. The content builder produces private documents independently of the campaign switch. Stop that command with Ctrl+C. Pause Core separately for payment or delivery incidents. See [consent controls](CONTROLS.md) for request, confirmation, withdrawal and permanent suppression using synthetic IDs only. No identity is opted in by viewing a guide. The weekly pass checks consent and deduplicates per person and offer. Retry an interrupted batch within the same day. No backfill or recurring process is installed.

## Zero-additional-cost channels

- **Search.** Use one original guide per offer with its worked example, a relevant free tool and one preview. Publish only on a separately approved existing host with confirmed zero incremental cost. Remove private links and replace them with reviewed public destinations. Never index the demo or admin pages. Search Console needs a verified property, permission and a manual page-only export. Use `python -m growth.search_review https://example.invalid 2027-01 < pages.json` only with synthetic rehearsal data now. See [source requirements](OWNER.md). No query strings or contact data.
- **LinkedIn.** After authorization, use the owner's existing account. Adapt one generated teaching post, disclose ownership and add a public sample link only when permitted. Do not automate posting, tag strangers or send invitations. Avoid unverifiable claims.
- **Community answers.** Check the rules of a relevant maker, design or bookkeeping forum. Use the generated answer only for an existing relevant question where commercial participation is permitted. Give the useful calculation or checklist in the reply. Omit links where prohibited. Skip self-promotion bans. Never repeat the same answer across groups.
- **Opportunities.** The local parser filters permission-cleared OCDS snapshots and reconciles cancellations. The bundled file is synthetic. A future operator must verify reuse terms, remove personal information and supply full snapshots with `--source contracts-finder`. Check deadlines and eligibility manually. No scraping, bidding or outreach.
- **Referral and email.** Existing demos test attribution and consent only. Real partner agreements, disclosures, verified consent, authenticated provider, suppression sync and independent shutdown require separate work and owner approval. No sender exists. Skip any channel requiring spend.

## First 30 days after authorization

|Window|Owner action|Review decision|
|---|---|---|
|Days 1–3|Check the [launch gates](LAUNCH.md), verify the approved public links, record the cohort start and test measurement with staff excluded.|Stop if an amount, grant or attribution is incorrect.|
|Days 4–7|Lead with the gross-margin guide and free calculator. Share one approved worked example on the owner account.|If visits arrive without preview interest, check whether the headline matches the example.|
|Days 8–14|Release the planner comparison and project-brief example. Review permitted questions twice. Give useful answers only where welcome.|If people ask about currency conversion or file editing, clarify the limitation above the preview.|
|Days 15–21|Demonstrate quotation versus invoice. Recheck support issues and checkout abandonment. Review one public-notice export.|If qualified visitors fail to buy, inspect file clarity, login barriers and checkout errors before changing any price.|
|Days 22–27|Update the strongest relevant guide. Test one wording change at a time. Reconcile receipts, fees, refunds and verified support outcomes.|Pause on wrong delivery, unintended contact or unresolved payment mismatches.|
|Days 28–30|Run the scorecard, document the denominator and review each channel and offer.|Continue, revise or pause each channel. Do not infer causal lift from a small sample.|

## Scorecard

Proposed decision targets for one 30-day cohort, **not forecasts or actual results**. Aim for 300 qualified visitors, 2% visitor-to-buyer conversion, USD 45 in catalogue sales after refunds and 80% satisfied among at least five respondents. At 300 visitors, 2% requires six buyers. Revenue depends on the mix. Satisfaction below five responses remains unassessed.

Copy the blank cohort.csv to a private monthly file. Use authorized, deduplicated and aggregated records only. Group one row per purchased offer and first qualifying channel. For nonbuyers use the first qualifying offer. Count each person once. For buyers with multiple offers use the first purchased offer and include only orders for that offer in this cohort metric. Reconcile all other sales separately. Do not treat clicks as unique people. Without a lawful method to deduplicate and match purchases, leave the report unscored.

- offer is one of the nine IDs in [commercial operations](PHASE7.md). channel is search, linkedin, community, referral, direct or unknown.
- qualified counts distinct nonstaff, nonbot visitors who opened an offer and requested its preview or started checkout. buyers counts those visitors with a verified paid order. orders counts matching verified orders, excluding simulations and repeats of the same receipt.
- refund_cents is the USD amount refunded for those orders. Sales equal catalogue price times orders less refunds, before taxes, fees and other costs. Use only unchanged full-price USD orders. This metric is neither profit nor settlement.
- responses counts at most one voluntary post-delivery rating per buyer. satisfied counts 4 or 5 on a five-point scale. Never enter names, email, identifiers or testimonials.

Run `python -m growth.acquisition score "$HOME/autoforge-review/month.csv"`. An empty file is rejected. Replace the full snapshot on updates. Never sum repeated snapshots. The console reports targets, attainment and channel and offer breakdowns. Attribution and source validity are owner attestations. Keep these results separate from growth.monitor simulation counts and growth.desk triage test receipts. No live collector is installed.

## Integration handoff

Agent 2 should compare the five sample captions and PDFs to production/INVENTORY.md and rerun growth.check_listings after any format change. Agent 1 should rebuild both images from the same revision and run checks/preflight.py before private startup. A source-only acquisition update does not update existing images. Keep the private API, credentials and marketing register separate. See [owner deployment](../OWNER.md) and [protected recovery](../RECOVERY.md). No agent or external channel is contacted by these steps.
