# R04 · MVP product specification (draft)

Baseline: [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc).
Pending R02/R03 evidence and R05 architecture acceptance. Do not mark R04 complete.

## Scope
Preserve the existing offline Python checksum CLI. Add a separate local Go restore-drill command for synthetic PostgreSQL data; no cloud, paid service, arbitrary SQL, host paths, external database connection or production restore. The first adapter is PostgreSQL logical archive; Restic only after a successful database drill.

## Proposed input and output
Accept a reviewed locally present official PostgreSQL OCI digest (no mutable tag or automatic pull), bounded timeout, RTO budget in milliseconds and synthetic RPO/data-gap budget in seconds. Generate fixtures internally; no credentials or customer data accepted. Require rootless Podman and isolated source/target containers. Reject rootful/remote execution, unreviewed image, invalid limits and unavailable runtime.

Version evidence as `recover-invariant.restore.v1`: status, failure stage/code, image reference, measured elapsed milliseconds (restore target start through validated health), observed source and restored synthetic watermark or null, data-gap seconds or null, row and health checks, cleanup outcome. Report observations only; no raw archive, rows, logs or secret values. Explicitly separate unavailable evidence from failed evidence. Exit 0 only for successful restore, invariants, budgets and verified cleanup; exit 1 for failed checks/restore/cleanup; exit 2 for invalid input or unsupported runtime. Document pre-1.0 compatibility and no real recovery SLA.

## Acceptance fixtures
- Known synthetic data: restore exact sorted rows, constraints and health query; compare the latest restored event to a known later source event. Use monotonic timing and report actual measured values.
- Corrupted archive: fail closed; no success claim, check cleanup of both disposable containers.
- Budget exceeded: evidence retains measurement and reports finding; no pass.
- Unavailable/invalid runtime: fail before creation, no report of completed restore.
- Interrupted operation and cleanup failure: surface distinct failure and absence of verified cleanup; never delete resources not owned by the drill.
- Repeat from a clean checkout; record versions, digest and CI evidence.

Before: high-level roadmap only. After: proposed contract, exit behavior, explicit acceptance cases, non-goals. External feedback, implementation review and actual runtime acceptance remain outstanding.
