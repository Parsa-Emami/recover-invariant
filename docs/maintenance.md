# Continuous maintenance

The maintainer owns repository health, dependency decisions, and release readiness. The current support scope is the public offline CLI on `main`. The [stable support and rollback policy](stable-release.md) governs future supported versions.

## Monitoring and triage

| Signal | Cadence and evidence | Maintainer response |
| --- | --- | --- |
| Test, contract, benchmark and clean-checkout regressions | Main pushes, with exact SHA and run links in the [maintenance report](https://github.com/Parsa-Emami/recover-invariant/actions/workflows/r18-maintenance.yml) | Review the first failing job and compare against the last healthy revision. Open a linked issue or revert a confirmed regression through a reviewed PR. |
| Dependency and secret checks | Main pushes and Tuesdays at 03:37 UTC. The existing dependency guard and pinned Gitleaks scan run in CI. | Review tool or signature changes and handle suspected exposure through [private reporting](../SECURITY.md). Rotate affected credentials with their owner if exposure is confirmed. |
| CodeQL and OpenSSF Scorecard | CodeQL Tuesdays at 04:23 UTC; Scorecard Sundays at 14:15 UTC and on supported repository events. | Review alerts in GitHub Security with maintainer access. Compare [published Scorecard results](https://api.scorecard.dev/projects/github.com/Parsa-Emami/recover-invariant) by commit, date and check. Investigate score changes at the check level. |
| Source artifact integrity | Release rehearsal and attestation on each main push. | Investigate checksum, provenance, signed SBOM or source mismatch before using an artifact. Follow [release verification](release-readiness.md). |

The GitHub Actions maintenance report is read-only and runs daily at 06:41 UTC. It also runs after each main-push release rehearsal completes and can be dispatched on `main`. The workflow runs the monitor from the trusted default branch and reads the triggering revision as data. It checks eight push workflows for the exact selected SHA, reports freshness for the most recent push or scheduled CI, CodeQL and Scorecard runs, and records the public Scorecard score with its source revision. A missing run, a completed run without success, a queue or job with no update for 90 minutes, a recurring signal older than eight days, or inaccessible or invalid evidence requires attention. Recent in-flight runs appear as pending. A fresh numeric Scorecard result describes the commit shown in its row. The workflow checks observe run execution and delivery. Use the Security tab for alert disposition and the readiness register for publication.

For a local report from a reviewed main checkout, run:

```sh
python3 -B maintenance_health.py "$(git rev-parse HEAD)"
```

Public GitHub API requests can be rate-limited. GitHub Actions supplies a read-only token to the GitHub API requests. Scorecard is queried without that token. Review Actions notifications and the latest run date during weekly triage, including when a schedule has produced no new runs. GitHub may delay schedules or disable them for inactivity. After checking the workflow state, run it manually and record the actual recovery run. For a transient failure, rerun once and preserve both results.

## Dependency lifecycle

- Review [Dependabot update PRs](https://github.com/Parsa-Emami/recover-invariant/pulls?q=is%3Apr+author%3Aapp%2Fdependabot) weekly. The deployed configuration opens weekly GitHub Actions updates. Review upstream release notes, licenses, provenance, permissions and the full commit pin before merging. Keep CodeQL action updates grouped so initialization, analysis and SARIF upload use the same revision.
- Track owner, version or digest, review evidence and disposition when updating CI tools or experimental images. Examine Gitleaks and its Go toolchain alongside the action pins. Scan candidate images and third-party binaries in their draft workflows and verify actual scanner coverage. If a runtime dependency is introduced, add lock-based advisory scanning and license review in the same PR.
- Triage exploitable or critical security alerts before routine updates. Verify applicability using the exact dependency, scanner date and coverage. Put sensitive details in a private advisory and record sanitized follow-up only when appropriate.

## Technical debt and release lifecycle

Review the [roadmap](../ROADMAP.md) and [release blocker register](../release-readiness.json) monthly and before any proposed release. Record an owner, next action, acceptance evidence and disposition for each blocking issue. Prioritize security, integrity and reproducible regressions over feature work.

| Work | Tracking | Evidence to close |
| --- | --- | --- |
| PostgreSQL image and core engine | [Draft #16](https://github.com/Parsa-Emami/recover-invariant/pull/16) | Review the [passing patched candidate](evidence/stable-readiness-20261130.md), verify distribution provenance and licenses, and finish core acceptance. |
| Restic integration and provenance | [Draft #19](https://github.com/Parsa-Emami/recover-invariant/pull/19) | Review candidate platform and upstream dependencies, and attach product integration evidence after R07. The upstream binary signature has been verified. |
| Independent human validation | [Issue #31](https://github.com/Parsa-Emami/recover-invariant/issues/31) | Verify sanitized and consented results using the [independent testing protocol](independent-testing.md). |
| Release identity and support | [Stable readiness](stable-release.md) | Complete product acceptance, approve tag protection and exact version, verify final SBOM and signed artifacts, and document supported versions and rollback. |

Run `python3 -B stable_readiness.py` before proposing a release. Exit 1 reports active blockers. Exit 2 indicates malformed evidence. Once the applicable gates are satisfied, seek a reviewed publishing PR, update [CHANGELOG.md](../CHANGELOG.md), attest the exact candidate, and verify archive, SBOM and signatures. On a bad published version, record the advisory or withdrawal and issue a new verified version under the rollback policy.
