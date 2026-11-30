# Product status and known limitations

Snapshot: 2026-11-30. [Roadmap](../ROADMAP.md) remains the phase authority; dates and evidence refer to the measured candidate revisions, not every future commit.

| Capability | Main / acceptance status |
| --- | --- |
| Offline SHA-256 CLI and v1 contracts | Implemented on main; local synthetic evidence only |
| File security boundary | Implemented on main; POSIX and trusted-directory assumptions; no hostile local-account sandbox |
| Performance and clean-checkout harnesses | On main; synthetic warm-cache measurements and automated reproduction |
| PostgreSQL restore | [Draft PR #16](https://github.com/Parsa-Emami/recover-invariant/pull/16); [patched candidate passed the exact-image advisory gate and synthetic rootless restore checks](evidence/stable-readiness-20261130.md); product acceptance pending |
| Restic | [Draft PR #19](https://github.com/Parsa-Emami/recover-invariant/pull/19); signed upstream 0.20.0 executable, four synthetic cases and binary scan verified; product integration pending |
| Web workspace / network API | Not shipped; conditional on user discovery |
| Independent testing | Zero verified external testers in the current register |
| Public beta / stable release | Not accepted or published as part of these phases |

Evidence: [R07](evidence/R07-live-20261129.md), [R11](evidence/R11-offline-hardening.md), [R13](evidence/R13-review-20261129.md), [benchmark](benchmark.md). R03 needs three actual interviews; R02 comparison is incomplete. R04 and R05 remain drafts. CI and AI/maintainer review do not substitute for independent evidence. Checksum is not restore proof, synthetic RPO is not production RPO, and a zero-finding scan is limited to its scanner coverage. No production SLA, platform certification or stable compatibility promise exists.

R15 provides [source artifact and attestation rehearsal](release-readiness.md), not a published beta. The current workflow cannot publish a GitHub release.

R16 [stable readiness](stable-release.md) remains blocked; no supported stable version.

R18 [maintenance monitoring and runbook](maintenance.md) cover CI health, recurring supply-chain checks and source-artifact rehearsal.

R17 community infrastructure and [starter tasks](community.md) are available; no independent human acceptance is claimed.
