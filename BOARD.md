# Integration board

|Priority and owner|Work and dependency|Acceptance|Status|
|---|---|---|---|
|P0 Agent 1|Foundation from initial main|Nine schemas and valid mock data, invalid inputs rejected|PR #1 open|
|P0 Agent 2|Production adapter against v1 production_job|Return deliverable for matching job, demonstrate failed quality check and replay safety|Available on foundation branch|
|P0 Agent 3|Catalog and campaign adapter against v1 product, service and marketing_campaign|Validate both offer types, reject missing references, no sends|Available on foundation branch|
|P1 Agent 1|SQLite workflow after contracts|Simulate verified payment through secure delivery, test retries and access controls|Sandbox in PR #1|
|P2 Agent 1 with 2 and 3|Adapter integration after P0/P1|Clean install, failure recovery, review and owner walkthrough|Waiting for adapters|
