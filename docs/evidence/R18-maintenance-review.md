# R18 maintenance review

## Baseline

[Main at R17](https://github.com/Parsa-Emami/recover-invariant/commit/b4658e62243116af751cdba609e8f4fd7a250302) had passing [CI](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46260062729), [CodeQL](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46260062749) and [Scorecard](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46260062680). The [public Scorecard API](https://api.scorecard.dev/projects/github.com/Parsa-Emami/recover-invariant) reported **6.8/10** at that SHA on 2026-11-29 12:01 UTC. The artifact rehearsal was path-filtered on main, leaving that exact revision without a push-triggered attestation rehearsal.

## Code review

- The release rehearsal now runs on each main push. Trusted signing keeps its original repository/ref/event guard and dedicated permissions. The checks verify synthetic offline source, its SBOM and provenance, and attach the verified files as temporary Actions evidence. The follow-on monitor uses default-branch code and reads the triggering revision as data.
- CI runs its existing pinned dependency and secret checks on a weekly schedule. CodeQL, Scorecard and Dependabot retain their existing schedules and permissions.
- The report checks exact push workflow identity and observes recurring freshness. It distinguishes missing, pending, stale, failed and inaccessible evidence. Report inputs are read-only. GitHub authorization is confined to the GitHub API request, and the Scorecard JSON supplies the numeric result and revision.
- The update adds no runtime package or production integration. The [blocker register](../../release-readiness.json) remains authoritative for stable readiness. The last recorded PostgreSQL image scan and independent evidence are tracked in the [runbook](../maintenance.md).

The [maintenance report](https://github.com/Parsa-Emami/recover-invariant/actions/workflows/r18-maintenance.yml) and [release workflow](https://github.com/Parsa-Emami/recover-invariant/actions/workflows/release.yml) provide run evidence by revision. See the pull request for final review and the exact CI results.
