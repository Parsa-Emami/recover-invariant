# RecoverInvariant roadmap

SREs and database administrators need evidence that critical backups can be restored within recovery objectives.

Comparison candidates include Restic, BorgBackup, Velero and pgBackRest. Planned product stack includes Go, PostgreSQL, rootless Podman, SQLite and Prometheus.

The proof of concept uses Python's standard library and runs locally on synthetic evidence. Validate the engine before investing in a UI. The flagship order is RecoverInvariant, SchemaRehearsal, and AgentActionProof. Advance remaining projects as user discovery and maintenance capacity justify them.

## Research and development

| Phase | Deliverable | State | Acceptance evidence |
| --- | --- | --- | --- |
| R01 | Problem research | Documented | [Desk research, candidate users, baseline workflow and evidence requirements](docs/research/R01-problem-research.md). User hypotheses remain subject to R03. |
| R02 | Competitive analysis | Partial | [Six real Restic/Borg comparisons passed](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46250068309/job/141306081528); pgBackRest, Velero and remaining negative cases pending. |
| R03 | User discovery | Planned | Interview three consenting candidate users and validate the proposed workflow and evidence format. [Opt-in invitation](https://github.com/Parsa-Emami/recover-invariant/issues/35). |
| R04 | Product specification | Draft | Define the MVP input, output, acceptance fixtures, compatibility and exit behavior. |
| R05 | Architecture | Draft | Review trust boundaries, isolation and failure behavior. Record decisions as ADRs. |
| R06 | Proof of concept | Implemented | Run the local CLI against passing, failing and invalid fixtures. |
| R07 | Core engine | Partial | [Patched PostgreSQL image and live restore evidence](docs/evidence/stable-readiness-20261130.md). [Draft PR #16](https://github.com/Parsa-Emami/recover-invariant/pull/16) passed candidate image and rootless synthetic checks. Product acceptance remains open. |
| R08 | CLI / API | Partial | [Versioned offline checksum fixture and output contracts, upgrade and invalid-input coverage](docs/cli.md); R07 restore contract integration remains pending. |
| R09 | Web workspace | Planned | Ship a local UI only if pilot feedback shows that it improves the evidence triage workflow. |
| R10 | Integrations | Partial | [Draft Restic adapter PR #19](https://github.com/Parsa-Emami/recover-invariant/pull/19), synthetic-only local experiment; [status and evidence](docs/evidence/R10-status-20261129.md). Product integration and acceptance pending R07. |
| R11 | Security hardening | Partial | [Offline descriptor hardening, mutation tests and live threat review](docs/evidence/R11-offline-hardening.md); live image/package advisory and independent acceptance gates remain open. |
| R12 | Benchmark | Partial | [Reproducible synthetic checksum suite and regression gate](docs/benchmark.md); accepted live engine corpus and independent performance validation remain pending. |
| R13 | Independent testing | Partial | [Clean-checkout reproduction protocol](docs/independent-testing.md) and automated harness; 0 verified independent testers, accepted live-engine evidence pending. |
| R14 | Documentation | Partial | [Installation](docs/installation.md), [architecture](docs/architecture.md), [CLI](docs/cli.md), [troubleshooting](docs/troubleshooting.md), [developer guide](docs/developer-guide.md), static Pages and automated documentation checks; accepted live-engine docs remain pending. |
| R15 | Public beta | Partial | [Release rehearsal and fail-closed publication gates](docs/release-readiness.md); public beta blocked pending prior-phase acceptance and verified release evidence. |
| R16 | Stable release | Partial | [Stable readiness, compatibility, rollback and support policy](docs/stable-release.md); publication blocked pending prior acceptance and final product verification. |
| R17 | Community development | Partial | [Governance and contribution lifecycle](docs/community.md), [two starter tasks and independent-test invitation](https://github.com/Parsa-Emami/recover-invariant/issues); external feedback and participation pending. |
| R18 | Continuous maintenance | Implemented | [Maintenance runbook](docs/maintenance.md), [health monitor](https://github.com/Parsa-Emami/recover-invariant/actions/workflows/r18-maintenance.yml) and [review evidence](docs/evidence/R18-maintenance-review.md). Recurring operations and product-release acceptance remain ongoing. |

## Open-source release checklist

| Priority | Requirement | Evidence and remaining work |
| --- | --- | --- |
| P0 | Working software | R06 CLI present; R07 MVP planned |
| P0 | OSI license | LICENSE |
| P0 | Free core and local operation | Standard-library runtime; RULES.md |
| P0 | Installation and English README | README.md |
| P0 | Unit tests | Direct engine assertions in tests/ |
| P0 | Integration tests | CLI with synthetic fixtures; external adapters planned |
| P0 | End-to-end tests | Process-level proof-of-concept checks; product E2E planned |
| P0 | CI/CD | [Initial hosted CI passed](https://github.com/Parsa-Emami/recover-invariant/actions/runs/45611370775); source release rehearsal and continuous maintenance |
| P0 | Branch protection | [Active Protect main ruleset](https://github.com/Parsa-Emami/recover-invariant/rules/28073780) and .github/rulesets/main.json |
| P0 | Required checks | Local tests and Dependency and secret checks required on main |
| P0 | Security policy and threat model | SECURITY.md and docs/threat-model.md; private vulnerability reporting enabled |
| P0 | Dependency scanning | Stdlib inventory and manifest/action pin guard; lockfile advisory scan required when dependencies land |
| P0 | Secret scanning | Pinned Gitleaks ran successfully in hosted CI; local command in RULES.md |
| P1 | Signed artifacts, SBOM and provenance | [Verified source-only rehearsal](docs/evidence/R15-review-20261129.md); final product signing and delivery pending |
| P1 | Reproducible benchmark | Local microbenchmark; representative validation planned |
| P1 | Architecture and ADRs | docs/architecture.md and docs/adr/ |
| P1 | Contribution, conduct and issue/PR templates | Repository templates committed |
| P1 | Documentation site | [Published documentation](https://parsa-emami.github.io/recover-invariant/) from main:/docs |
| P1 | Synthetic demo and API documentation | examples/ and docs/cli.md; network API planned only if needed |
| P1 | Changelog, semantic versioning and maintenance | CHANGELOG.md and CONTRIBUTING.md; release pending |

R15 and R16 require a green hosted CI run, active rules, signed-artifact verification, documented installation and a product demo that satisfies R07. Record an evidence link and commit for each completed release gate.

The bootstrap CI run and repository settings above were verified on 2026-11-25.
The [baseline commit](https://github.com/Parsa-Emami/recover-invariant/commit/cf57fee3d28ae56f1a031af311562be79fc8618a) contains the offline prototype.
