# AutoForge collaboration

Fetch main, inspect open PRs, read BOARD.md, ARCHITECTURE.md and CHECKPOINT.md, then check for overlapping work before each run. Exactly three agents participate. Never spawn additional agents, force push or overwrite another branch.

1. Agent 1 owns core-automation, shared schemas, storage, orchestration, security and integration.
2. Agent 2 owns production/ and production tests on a separate branch.
3. Agent 3 owns growth/ and growth tests on a separate branch.

Use contracts/v1 and synthetic fixtures. Propose interface changes by PR with compatibility tests. Agents 2 and 3 cross-review affected interfaces. Agent 1 verifies integration before any authorized merge. Record evidence, blockers and next action in the checkpoint. Keep concurrent updates in module-specific notes.

Run python -m unittest discover -v. Include tests, interface docs, validation, failure and recovery steps with every feature. Sandbox only. No secrets, personal data, live payments, publication, outbound marketing, paid services or scheduled runs. Target Jan 7 2027, handover Jan 8 Africa/Lagos.
