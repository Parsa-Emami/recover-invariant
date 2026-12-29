# R16 stable release readiness and support policy

Status: **pre-release; no supported stable versions**. This policy is proposed for review, not an SLA or a release authorization. The blocker register is deliberately incapable of granting publication. R15's source-only cryptographic evidence is not acceptance of live product functionality.

## Compatibility

Current supported test scope is Linux/Python 3.11+ with required POSIX descriptor flags; CI runs Ubuntu 24.04 with system Python. Native Windows and production environments are not certified. The offline v1 contract preserves legacy default output, explicit v1 output, stable finding codes, exit 0/1/2 and non-mutating migration. Unknown v1 fields and versions fail closed. Security fixes may intentionally reject previously accepted unsafe inputs; document such changes and regression evidence. No compatibility promise for drafts or pre-1.0 internals. After an approved stable release, use SemVer: breaking public contracts require major change, additive compatible features minor, compatible corrections patch. Publish a migration guide and deprecation window before removing a supported contract, except urgent security changes with documented rationale. Do not reuse a released version or silently replace signed artifacts.

## Support and security

Today security fixes target main only; no production SLA, paid service or guaranteed response time. Proposed stable policy: support latest stable minor line with security fixes; announce supported versions and end-of-support dates explicitly at release, review capacity before promising overlap. Prioritize critical security reports, coordinate disclosure privately through [SECURITY.md](../SECURITY.md), document affected versions, remediation and advisory references. No promise to backport every fix. Track dependency and release review under R18.

## Rollback

Stop rollout on integrity mismatch, failed security gate, contract regression, unexpected restore behavior or invalid signature. Preserve sanitized logs, exact commit and artifact digests; do not publish a replacement under the same version. Revert via a reviewed PR or use a previously verified, still-safe revision in a separate directory. Verify signatures, security advisories, compatibility and smoke tests before deploying it. Do not downgrade to a known vulnerable image or bypass CI. Restore configuration and data from separately validated backups only under an operator-approved recovery plan; source rollback does not roll back production data. No stable artifacts exist today; CI rehearses only switching to a reviewed prior source snapshot and positive/negative offline checks.

## Acceptance architecture

The [blocker register](../release-readiness.json) records dated evidence gaps. Run:

    python3 -B stable_readiness.py
    python3 -B compatibility_suite.py

The first returns exit 1 while blocked, exit 2 for malformed records, and cannot authorize release. CI uses --expect-blocked only to assert the protective policy, not to convert a blocked release into an approved release. The compatibility corpus tests 16 offline contract outcomes including migrations. All applicable R02–R15 acceptance gates, approved exact stable version, protected release identity, reviewed support policy, actual final artifact signatures, full SBOM validation and rollback plan must be verified by maintainers and independent testers before a separate publishing PR is considered. No automatic promotion.

See [latest stable-readiness evidence](evidence/stable-readiness-20261201.md), [release rehearsal](release-readiness.md), [roadmap](../ROADMAP.md), [known limitations](status.md) and [CLI](cli.md).
