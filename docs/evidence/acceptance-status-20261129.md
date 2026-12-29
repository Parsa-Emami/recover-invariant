# Acceptance status — 2026-11-29

Baseline main: [68a5ae0](https://github.com/Parsa-Emami/recover-invariant/commit/68a5ae0aa2aa33a327bbf975716289873f8d97c8).
The [main CI](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46249292953), [Python CodeQL](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46249292968) and [Scorecard workflow](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46249292930) completed successfully.

- R02 [PR #12](https://github.com/Parsa-Emami/recover-invariant/pull/12): executable Restic/Borg experiment; initial run failed at Restic version reporting (exit 1); corrected in [5bfb566](https://github.com/Parsa-Emami/recover-invariant/commit/5bfb566bfdbb194706917e34f5abf03a21c5eb5e). Do not mark accepted until measured comparison, remaining reference tools and interruption coverage are recorded.
- R03 [PR #13](https://github.com/Parsa-Emami/recover-invariant/pull/13): 0/3 verified interviews; do not substitute generated participants.
- R04 [PR #14](https://github.com/Parsa-Emami/recover-invariant/pull/14) and R05 [PR #15](https://github.com/Parsa-Emami/recover-invariant/pull/15): proposed specification and ADR only; pending validation and review.
- R07 [PR #16](https://github.com/Parsa-Emami/recover-invariant/pull/16): three live cases passed on candidate 62af6f58. [Measured evidence](R07-live-20261129.md). [Go CodeQL on earlier candidate](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46249815429/job/141305261494) passed. Image scan/pinned repeat and residual gates remain open. Candidate is not merged.
- R08–R18: no new acceptance claimed; preserve roadmap states. Independent users, production evidence and release attestations must not be fabricated.
- [PR #10](https://github.com/Parsa-Emami/recover-invariant/pull/10): release attestation action update; release-path acceptance not yet demonstrated.

This evidence-only PR intentionally does not change runtime code, ROADMAP phase states, workflow permissions, branch protection or release gates. It records candidate measurements separately from main implementation.
