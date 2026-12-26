# AutoForge commercial operations · nine offers

**Private acceptance only.** Keep Paystack disabled during merchant review and pending separate provider-test and live approvals. No NGN configuration or automatic conversion. No public site, live processor, mail delivery, platform posting, source polling or unattended task is installed. All steps below use an existing machine and zero additional spend. Buyer needs and targets are hypotheses.

## Start with the signed-in storefront

Follow [private owner setup](../OWNER.md) from this reviewed revision. Rebuild API and worker together. The owner setup prompts separately for intake and automatic delivery. Decline anything awaiting approval. The five ZIP offers default to hidden. Staff use the private client-certificate listener on 9443. Test customers use the assigned account on 8443. Keep the legacy /store overlay off.

The customer sees only enabled offers. Expand **Worked example and limits** to download sample PDFs and compare available bundles. Choose an offer, verify the displayed USD amount and format, then review a pending test order. Service customers enter synthetic fields. A document currency label never changes the USD charge. Never submit a real payment. Use the isolated acceptance harness below to exercise fulfilment. For a failed download, open Request support on the order. Staff should inspect urgent tickets and payment exceptions before retrying. Never ask for payment secrets or replace a one-use link through chat.

|Offer ID · USD per order|High-intent question and audience|Demonstrate before selection|
|---|---|---|
|pricing-v1 · 7|Retailer comparing markup with margin|Show six-item gross profit and the free margin tool. Exclude overhead.|
|planner-v1 · 12|Maker preparing a named collection|Show the business name, six labels and one currency. Replace example costs manually.|
|brief-v1 · 9|Freelancer defining deliverables|Compare a vague print request with measurable approval criteria. Customer supplies the text.|
|billing-v1 · 6|Service business quoting or invoicing one item|Compare expiry and due dates. Pick one document. Recalculate edits manually.|
|cash13-v1 · 12|Owner testing a supplier payment against a reserve|Find the weekly low and move one outflow. Check daily liquidity separately.|
|reorder-v1 · 9|Retailer deciding how much stock to buy|Compare four and eight incoming units. Maximum 20 lines. No ordering connection.|
|followup-v1 · 8|Consultant checking partially paid invoices|Update the date and amount paid. Up to 20 documents. No reminders are sent.|
|collections-v1 · 16|Freelancer checking when to expect cash|Move one tracker balance to the forecast manually. The two individual files cost USD 20 together.|
|operations-v1 · 22|Small business balancing receipts and inventory|Compare a reorder against a delayed receipt. Includes the same two tools plus reorder. The three individual offers total USD 29.|

The first four provide one selected output. Pricing and planner use FODS or XLSX, brief and billing use FODT or DOCX. Each also offers PDF or a ZIP. Review [format limitations](MONTH_ONE.md). The five newer offers are ZIP only. Each component has blank and worked XLSX files, PDF, instructions and proposed licence. Unzip and use LibreOffice Calc on Linux. Native Excel, mobile editing and automatic synchronization are unverified. Do not buy overlapping bundles for the same files.

## Set up local acquisition once

Use Python 3.12 on Linux with the locked dependencies from the approved private installation. Work at the repository root in that virtual environment. No AI account, API token or public listener is needed. Use a private encrypted directory outside source. For a returning operator reuse the same register, skip init and choose a fresh output directory for each editorial build.

```sh
umask 077
export REVIEW="$HOME/autoforge-review"
mkdir -p "$REVIEW"
export GROWTH_REGISTER="$REVIEW/register.sqlite"
python -m growth.desk check
python -m growth.outreach init
python -m growth.acquisition build "$REVIEW/nine"
python -m growth.calendar_review set --campaign cash13-v1 --weekday 0 --hour 9
python -m growth.calendar_review report
python -m growth.dashboard > "$REVIEW/dashboard.html"
```

Open the dashboard locally. Open nine/INDEX.md for nine original search articles, LinkedIn drafts, community replies, sample links and demonstration scripts. The generated links point to private review routes. Run `python -m growth.web` on loopback and visit http://127.0.0.1:8090/learn to review all nine guides and /offers/ followed by an ID. Stop with Ctrl+C. The demo permits only four simulated checkouts. The other five are preview-only there. Never expose it or index it.

## Daily owner controls

**Emergency stop** — run `python -m growth.outreach stop`. This cancels pending drafts and stops local campaign processing and referral attribution. It cannot recall exported files. Pause store intake separately for fulfilment or payment incidents. Keep suppression records when restoring backups. If the register is unavailable, keep campaigns closed. Restore a consistent offline copy with all writers stopped and reconcile later withdrawals before resuming.

Repeat set for chosen IDs. Weekdays run from Monday 0 to Sunday 6 in Africa/Lagos. The following is a synthetic rehearsal. Review existing approvals before start because it reopens every approved campaign.

```sh
python -m growth.outreach request --person demo-0001
python -m growth.outreach confirm --person demo-0001
python -m growth.outreach approve --campaign cash13-v1
python -m growth.outreach start
python -m growth.desk campaigns
python -m growth.outreach review
python -m growth.outreach withdraw --person demo-0001
python -m growth.outreach suppress --person demo-0002
python -m growth.outreach pause --campaign cash13-v1
python -m growth.outreach stop
python -m growth.outreach audit
```

Run campaigns manually on the selected day at or after the hour. It commits each due weekly edition and eligible drafts together, once per week per campaign and once per synthetic person per campaign. If interrupted, retry that day. No backfill. Remove a slot with `python -m growth.calendar_review remove --campaign cash13-v1`. No subscription is created by visiting a page. Real opt-in, sender authentication, unsubscribe processing and partner consent require separate implementation and approval.

## Find and qualify opportunities

Run `python -m growth.intake < growth/notices.json` for synthetic screening. Approve pricing-v1 and start locally for that example to appear in the review queue. Stop afterward. Only after authorization use a permitted, minimized Contracts Finder OCDS full snapshot, with no personal data. Run `python -m growth.intake --source contracts-finder < notices.json` during a controlled review. The operator obtains the export, checks rights, scope, current status, deadline and eligibility. No URL is fetched. No bid, reply or direct message is generated.

Use the returned ocid, offer and exact released timestamp as shell variables. Mark one best fit using `python -m growth.dashboard --decide "$ocid" "$offer" "$released" qualified` or replace qualified with dismissed. Approval and global start are required. A newer revision invalidates the decision. A missing notice stays on file, so dismiss expired opportunities. Repeat imports do not multiply counts. Synthetic notices cannot qualify. Decisions are operator attestations.

Search review uses a verified Search Console property and a permitted page-only monthly export after authorization. See [source rules](PHASE6.md#zero-additional-cost-channels). Review each page once per property and month. Clicks do not identify buyers.

## Measure outcomes

Staff can select **Private studio traffic** for aggregate signed-in catalogue and PDF requests. Requests include retries. The activity log stores a random event ID, time and catalogue or approved sample slug. Keep logs private. Use `python -m growth.desk triage` with DB set to the private test database. Investigate exit 2 in the staff console. Exit 1 indicates a configuration or storage error.

Regenerate the HTML snapshot after each review. Add `--store "$DB"` for read-only private request, simulation and test order metrics. After commercial authorization, use a separate monthly copy of nine/cohort.csv following the [cohort rules](PHASE6.md#scorecard) across all nine IDs. Only supply consistent, deduplicated, permitted figures. Leave the optional flags out if unknown.

```sh
python -m growth.acquisition score "$REVIEW/month.csv"
python -m growth.dashboard --store "$DB" --cohort "$REVIEW/month.csv" --visitors "$distinct_visitors" > "$REVIEW/month.html"
```

Visitors means distinct eligible visitors in the same window, including those who did not qualify. The dashboard labels imported data unverified. It never infers commercial sales from test receipts. Targets for review after 30 days are 300 qualified visitors, 2% buyer conversion, USD 45 after refunds before costs and 80% satisfied from at least five voluntary responses. Review any unmatched receipts separately. Pause on incorrect files, charges, consent or privacy issues.

## First 30 days after separate commercial authorization

Use only approved existing accounts and zero-cost channels. Disclose ownership. Replace private links and review every claim before any permitted publication. Skip communities that prohibit promotion. Never automate posting or contact people from public notices.

|Days|Owner work, in order|
|---|---|
|1–3|Verify seller identity, rights, refund and privacy terms, support hours and tax treatment. Check approved checkout and recovery. Record a clean cohort baseline.|
|4–7|Review the pricing guide. Demonstrate the calculator on LinkedIn. Compare the personalized planner with the blank workflow. Check preview use.|
|8–10|Demonstrate project scope for freelancers. Answer one relevant permitted forum question about acceptance criteria. Review enquiries.|
|11–14|Show quote versus invoice. Demonstrate a partial payment for consultants. Compare the tracker with billing. Check abandoned orders and support.|
|15–18|Explain a reserve gap on the owner site. Demonstrate a delayed collection. Compare the two-file bundle. Review eligibility of imported opportunities.|
|19–22|Show incoming stock on LinkedIn. Answer a permitted retailer question about reorder triggers. Demonstrate operations across three files. Check bundle overlap.|
|23–26|Review permission-cleared search metrics. Inspect weak preview rates. Change one headline. Verify accessibility and support routes.|
|27–30|Reconcile orders and refunds. Review voluntary ratings. Generate the cohort report. Record a continue, revise or pause decision for each channel.|

## Acceptance and recovery

Run `python -m unittest discover -v` and `python -m unittest growth.check_listings`. With local Playwright and Chromium, run `python -m growth.journey` then `python -m growth.acceptance` on a private machine with port 8080 free. The second uses a disposable API, independent worker and in-memory payment transport. Use --all-formats only with the approved local worker image and Docker. Rerun the owner rehearsal inside that image. On failure stop intake, preserve the register, review catalogue parity and restore matching reviewed code and database backups per [recovery](../RECOVERY.md). Never enable a payment window to troubleshoot a fixture.
