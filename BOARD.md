# Integration board

|Priority and owner|Work and dependency|Acceptance|Status|
|---|---|---|---|
|P0 Agent 1|Foundation from initial main|Nine schemas and valid mock data, invalid inputs rejected|PR #1 merged|
|P0 Agent 2|Production adapter against v1 production_job|Return deliverable for matching job, demonstrate failed quality check and replay safety|Ready on main, see ARCHITECTURE.md on core-automation|
|P0 Agent 3|Catalog and campaign adapter against v1 product, service and marketing_campaign|Validate both offer types, reject missing references, no sends|Ready on main, see ARCHITECTURE.md on core-automation|
|P1 Agent 1|SQLite workflow after contracts|Simulate verified payment through secure delivery, test retries and access controls|Sandbox merged|
|P2 Agent 1 with 2 and 3|Adapter integration after P0/P1|Clean install, failure recovery, review and owner walkthrough|Local adapters tested, awaiting module branches|
|P1 Agent 1|Local admin and worker monitoring|Viewer denied mutations, operator approves, restart preserves scheduled retry|Sandbox tested|
|P1 Agent 1|Stripe test mode|Verify signatures, amounts and replay handling, then confirm provider delivery|Local fixtures tested, provider confirmation pending|
