# Hosting funding and costs

For the optional signed EUR trial, follow the [serverless owner procedure](ORACLE-DEPLOYMENT.md#serverless-trial--owner-procedure). The second host, POSIX copy, fixed initial permit and power drill below apply only to the original strict Linux mode.

The owner reports an unupgraded EUR promotional tenancy. Keep the existing disabled worksheet. Previous observations and a monthly reporting range are historical. A date without time and zone cannot establish the trial cutoff. Never enter an estimate of remaining balance as confirmed credit. The storefront and all nine offers stay in USD. No foreign exchange is performed.

Check **Billing & Cost Management**, the promotion/credit balance and expiration shown on the account, subscription type and any welcome or extension notices. Use authoritative provider dates with timezone, never an instance date. Compare Cost Analysis across **all** regions and compartments and the latest usage export with the trial balance. Include rate changes, any taxes, pending usage, storage performance units, reserved capacity, IPs, network egress, backups, object storage, monitoring and other services. Check eligible compute and memory rates separately and sum them for this VM. Ask Oracle through existing free support if scope, currency, usage lag, expiration or upgrade status is unclear. Do not authorize paid support. Never assume a budget alert is a spending cap.


## Owner console · one evidence set

Open Billing & Cost Management → Subscriptions and the current promotion. Record the applicable account classification, exact activation and expiration timestamps and the available credit with its actual as-of time. In the selected subscription find the rate card or request the official subscription-specific export from Oracle. Match billing currency, service, region, effective dates, unit, part number, volume tiers, minimums and discounts. Verify gross tax treatment and every active resource. Do not infer an EUR rate from a public USD list price or extrapolate from partial spending.

The official [usage model](https://github.com/oracle/oci-python-sdk/blob/fd09bc92051d7fbe9e34c5fec6650c7fd91ec90e/src/oci/usage_api/models/usage_summary.py) reports usage and cost. The [rate-card client](https://github.com/oracle/oci-python-sdk/blob/fd09bc92051d7fbe9e34c5fec6650c7fd91ec90e/src/oci/onesubscription/ratecard_client.py) supports subscription-specific listing. OCI CLI 3.99.1 exposes list_rate_cards with subscription and compartment identifiers. Check available commands in existing Cloud Shell using `oci onesubscription --help`. Availability and access depend on the subscription. No reliable no-cost automatic API proving a fresh promotional balance was established. The implementation uses manual authoritative evidence. Missing access or rate-card discrepancies block launch.

## Ubuntu · funding worksheet

Keep the template disabled until evidence exists. Missing facts stay null. Use a root-only file, with no OCIDs, personal data or secrets. For a **calculation only**, set funding to `oci-trial`, account to `trial-not-upgraded` only after verification, currency to the verified hosting unit (`EUR` or `USD`) and inventory_complete to true only after inventory. Operation is private or pre-launch (offline editorial work only). The shape is fixed. Disabled, migration-only, private-linux, oci-always-free and aws-trial grant no A2 runtime. A1 retains [its own policy](OCI-A1.md). AWS has no authorized deployment.

|Owner field|Evidence or unit|
|---|---|
|activated, expires|Actual promotion start and end, in UTC YYYY-MM-DDTHH:MM:SSZ|
|verified|Oldest reliable billing snapshot time across the inventory, never the time of copying stale data|
|authorized_until, stop_by|Owner funding authorization end and independent STOP completion ceiling, both UTC within the promotion|
|balance|Confirmed remaining promotional credits at verified|
|compute_hour, storage_hour, network_hour, other_hour|Upper-bound hosting costs per hour including all shared usage. Enter an explicit zero only if confirmed. If no defensible bound exists leave disabled.|
|unposted, reserve|Additional outstanding exposure and positive cash-equivalent promotional safety margin in the hosting currency|
|recovery_checked|UTC time of last independent restore drill or null|

One currency applies to the entire snapshot, including balance, compute, storage, network, other usage, outstanding costs, reserve and hourly and daily estimates. Verify every line in that unit before attesting to a complete inventory. If a rate is quoted only in another currency, leave funding disabled until Oracle confirms a same-unit rate. The controller rejects currency overrides and annotated amounts. It cannot detect an incorrectly labeled bare number. Keep accounts separate. The enrolled history must pin the same currency. An absent or changed binding requires reviewed re-enrollment. Never edit history to bypass this check. Storefront products and payments remain USD.

A displayed usage period is a reporting range. Leave activation, expiration, verification time, account type and rates unknown until independently confirmed. Never extrapolate hourly rates from a partial balance change.

All amounts are quoted plain nonnegative decimal strings with up to eight decimal places. No currency conversion. Round costs upward and balance downward. Refresh sooner than 23½ hours, immediately on changes. Never advance verified without new evidence. Inspect shows the hypothetical calculation, with WAT dates, UTC epoch seconds and a separate power denial. Inspect cannot restart services.

The controller charges 150% of the summed estimate, subtracts 48 hours of delayed usage plus unposted charges and reserves the larger of the owner's buffer or 24 more hours. If evidence lags further, increase unposted or stop. The earliest of expiration less 72 hours, buffered depletion, funding authority and approved stop is pinned across pulses. The independent guard pins the initial freshness ceiling. A backward clock, lost NTP, expired previous permission, changed account, stale or invalid evidence fail closed. No budget, manual estimate, alarm or scheduler guarantees a hard monetary limit.

At seven days review migration. At five days require a restore attestation less than 24 hours old or stop. Within one day of the pinned ceiling (normally four days before expiry), stop intake, new payment jobs and offline drafts. Already queued work can finish. Start shutdown at least 30 minutes before the effective deadline. If there is no safe window left, act immediately. Warnings and estimates are local only.


Edit /etc/autoforge-a2/rates.json and funding.json together while disabled. In rates.json use the same currency and verified timestamp. Every cost is an upper-bound hourly decimal string. Enter ocpu per OCPU and memory_gb per GB. Compute is one OCPU plus eight memory units. boot_50gb is the entire 50 GB volume, plus storage_performance and other_storage. Include public_ip, transfer and other_network. Other costs include backup, monitoring, scheduler, tax and other_resources. Bound variable traffic using enforceable limits. For a monthly charge use a defensible maximum hourly equivalent and include upfront exposure in unposted. If there is no defensible bound, leave disabled. Confirm each zero expressly. Aggregates must cover their detailed components. Keep a minimum EUR 25 reserve plus any higher policy requirement.

For this rollout set stop_by to **2027-01-01T00:00:00Z**, 01:00 Lagos. Verify sufficient separate funding and authority for the 15-minute cloud transition. The application drains earlier. Use authorized_until only for an actual approved funding boundary. Never extend the owner-selected stop. For an incomplete worksheet leave funding disabled and inventory_complete false.

```bash
cd /opt/autoforge
sudoedit /etc/autoforge-a2/funding.json /etc/autoforge-a2/rates.json
sudo python3 -B -m checks.a2 funding
```

The independent guard pins the earliest verified deadline at enrollment, **at most 24 hours from the billing as-of time**. Updating evidence cannot silently prolong that session. A new timestamp with an unchanged or increased balance, a same-time balance edit, an unexpected jump beyond conservative consumption plus pending exposure, or changed dates or currency triggers review. Never patch a live file in place. Stop safely before a funding change. A fresh window after a latch needs a separately reviewed handoff. If evidence or supervision is unavailable, preserve data and use [the emergency procedure](ORACLE-SECURITY.md).
