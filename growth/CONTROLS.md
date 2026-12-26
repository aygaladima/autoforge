# Private acquisition and monitoring

Run from the project root. No ChatGPT account, external service, scheduler or network is required for the following commands. No transport or live mode exists. Use synthetic data only. The operator register is separate from the Core order database. Never point it at Core or check it into Git.

## Stop first

With GROWTH_REGISTER pointing to the existing private register, run `python -m growth.outreach stop`. This closes the local referral gate and cancels open email drafts. A campaign pause affects only that offer. Neither operation revokes orders or interrupts the worker. The separate editorial rehearsal can be interrupted with Ctrl+C and has no external effects. If a future sender is connected, require its own deny switch and revoke its credentials at the provider before relying on it. No external sender is connected today.

## Local rehearsal

Create a new private register once. Reuse its absolute path across restarts, including for the shop process that tests referral links. Preserve the suppression records. Run the following with a synthetic identifier. These are operator simulations of a request and confirmation, with no email verification or actual subscription.

```sh
export GROWTH_REGISTER="$(mktemp -d)/demo.sqlite"
python -m growth.outreach init
python -m growth.outreach request --person demo-0001
python -m growth.outreach confirm --person demo-0001
python -m growth.outreach approve --campaign pricing-v1
python -m growth.outreach start
python -m growth.outreach draft --person demo-0001 --campaign pricing-v1
python -m growth.outreach review
python -m growth.outreach withdraw --person demo-0001
python -m growth.outreach suppress --person demo-0002
python -m growth.outreach pause --campaign pricing-v1
python -m growth.outreach stop
python -m growth.outreach audit
```

* The register starts stopped. A local filesystem operator grants approval for one offer. Available guide campaigns are pricing-v1, planner-v1, billing-v1 and brief-v1. Drafts require the global switch, per-offer permission and separate confirmed purpose. Only demo-0000 through demo-9999 are accepted. The shop's optional pricing tips never imply email consent.
* At most one draft per identifier and offer, including cancelled drafts. No automatic retries. Withdrawing or suppressing cancels the person's drafts and prevents re-enrolment. Pause cancels pending drafts for the offer. Restarting does not restore cancelled drafts. The review command lists only drafts awaiting owner review. Audit shows the last 100 actions plus current suppression IDs. Restrict the private directory and backups to the operator.
* A referral rehearsal uses the exact local link `/offers/pricing-v1?ref=demo-studio` after local approval and start. The source is rechecked at confirmation. Disabled, missing or unreadable registers fall back to ordinary direct traffic. No commission, reward or partnership exists. The link is only a source hint and cannot change pricing.
* For an invalid request or missing register, stop and inspect the private operator configuration. Restore the last protected copy with suppression history intact. Never reset the register to bypass a stop. The private CLI has no remote administrative endpoint.

## Public notice screening

```sh
python -m growth.outreach screen < growth/notices.json
python -m growth.outreach review
```

This command screens a synthetic batch and stores first matches for owner review by OCID and offer. Repeating it adds no duplicates. Stored matches are historical leads. Revalidate updates and cancellations before any decision. See [research intake](README.md) for the bounded parser and source restrictions. No bids or communications are generated. For a permitted future feed, verify publication terms and timestamps, remove contact data upstream and use the source-labelled parser for each new release package. There is no connected feed today.

## Evidence and escalation

Run `python -m growth.monitor "$DB"` against the integrated synthetic shop database only. This opens it read-only and reports recorded growth events separately from verified simulation receipts, grouped by offer, currency, source and current order status. Amounts are integer minor units. The source link is written with the session mapping. Older or API-only orders may be unattributed. Orders lacking matching simulation provider, verified status, currency or amount are excluded from receipt totals. The checkout ratio uses linked receipts divided by recorded shop attempts. The channels table groups attempts and linked receipts by offer and source. The overall ratio is undefined for zero attempts or more linked receipts than attempts in any group. This is aggregate attribution, not proof of individual causation. Preview counts represent sample requests, including repeats. Simulation orders include provider-tagged orders even if receipt checks fail. Investigate mismatches with Core reconciliation before using the results. A subsequent delivery or replay does not add revenue. Never use these results as real traffic, income or unique visitor counts.

Use the authenticated operator dashboard's Enquiries view for local ticket IDs and priority, offer and topic. Handle security or sensitive escalations first. Check receipt and grant state privately before any remedy. No financial decision or automatic customer reply is authorized. Record the operator decision separately under an approved retention policy. A stopped shop does not erase Core activity.

## Weekly editorial review and reporting

Run manually from the project root with the existing GROWTH_REGISTER. Calendar entries do not grant campaign approval. There is no cron job, timer, contact export, remote feed or dispatch. The repository prohibits scheduled runs. The following example sets Monday at 09:00 in Africa/Lagos. Days are 0 through 6 starting Monday. Hours are 0 through 23.

```sh
python -m growth.calendar_review set --campaign planner-v1 --weekday 0 --hour 9
python -m growth.calendar_review report
python -m growth.calendar_review due
python -m growth.calendar_review remove --campaign planner-v1
python -m growth.outreach stop
```

Due produces local editorial suggestions only on the chosen day at or after the hour when both the global and offer gates are open. It records at most one edition per offer per ISO week, even after editing a slot. Missed days are skipped. Stop before changing campaigns. Remove a slot to prevent a later restart from reusing it. On a register error stop processing, check the protected path and restore suppression history. Never replace the register to repeat a review.

Report shows global and individual permissions, slots, cumulative editions, email draft states, aggregate consent states, matched notices and accepted search page reviews. These are local workflow counts. Review the audit log for blocked or duplicate attempts. No counts imply reach, leads, signups, revenue or consent by real people. In the separate discovery demo, source_events groups observed events by offer, action and source hint. A URL hint can be supplied by any visitor. Keep these data separate from the private studio.
