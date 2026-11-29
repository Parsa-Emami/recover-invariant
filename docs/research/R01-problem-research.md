# R01 · Problem research

**Date:** 2026-11-29. **Status:** desk research; no interviews or production trials claimed.
**Baseline:** [edfc2d60](https://github.com/Parsa-Emami/recover-invariant/commit/edfc2d60aaa3c51435f1b05d6844e2b27f5dc5f6).

## Problem and current workflow

A successful backup job or matching checksum establishes only part of recovery readiness. A database operator still needs to restore the archive into a safe target, validate usable data and application behavior, time the recovery, and preserve evidence. RTO is the allowed recovery duration; RPO is the latest acceptable point of recovered data relative to disruption. A synthetic drill can measure its own recovery elapsed time and data gap, but cannot establish production RTO/RPO compliance.

A candidate manual baseline is: inspect the backup and its logs; restore to a disposable environment; execute read-only logical invariants and a representative health transaction; compare the restored watermark to a trusted source watermark; record the elapsed time, configuration and cleanup outcome. This is a proposed baseline, not a claim about an interviewed team's practice.

| Candidate user | Hypothesized problem | Evidence needed |
| --- | --- | --- |
| PostgreSQL DBA | A valid archive may not restore or preserve expected rows | Restore exit, server version, row/constraint assertions, source and restored watermark |
| SRE/on-call engineer | Manual drill duration and cleanup are difficult to compare | Monotonic timing boundaries, readiness, failure stage, cleanup status and repeatability |
| Platform/security engineer | Restore operations may cross isolation or data boundaries | Rootless execution, isolated synthetic fixtures, no host mounts or network, version-pinned runtime, sanitized output |
| Audit/reliability reviewer | A green backup job lacks a repeatable recovery record | Versioned JSON evidence, exact tool/image versions, input digest, outcome and limitations |

## Existing approaches (documentation, not benchmarks)

- [PostgreSQL pg_dump](https://www.postgresql.org/docs/18/app-pgdump.html) creates a logical snapshot; [pg_restore](https://www.postgresql.org/docs/18/app-pgrestore.html) restores an archive. Neither a successful command alone nor a file checksum establishes application invariants.
- [pgBackRest guide](https://pgbackrest.org/user-guide.html) documents PostgreSQL backup and point-in-time recovery; it is a candidate adapter rather than a system to replace.
- [Restic repository operations](https://github.com/restic/restic/blob/master/doc/045_working_with_repos.rst) describe integrity checks and file restoration.
- [Borg 1.4.5 check documentation](https://borgbackup.readthedocs.io/en/stable/usage/check.html) describes archive and data-integrity verification.
- [Velero 1.19 restore reference](https://velero.io/docs/v1.19/restore-reference/) describes Kubernetes resources and volume restoration.
- [CMS contingency-plan exercise handbook](https://security.cms.gov/learn/information-system-contingency-plan-iscp-exercise-handbook) describes functional recovery and validation in relation to recovery objectives.

## Initial scope and non-goals

Start with a local PostgreSQL logical restore using generated data and rootless Podman. Do not replace existing backup tools, promise production recovery, access real databases, repair backups, mutate production infrastructure, or store real customer data. UI is deferred until user evidence supports it. The first experiment must distinguish integrity, recovery, application invariants, elapsed time and cleanup; no favorable result can substitute for missing evidence.

## Falsifiable hypotheses for R03

1. Operators need a restore evidence report, not a new backup scheduler.
2. The initial PostgreSQL logical drill covers a workflow that at least three prospective users recognize.
3. The proposed machine-readable report is useful enough to repeat and can be understood without reading raw logs.

Test through three real candidate-user interviews; record anonymized observations with consent, including counterexamples, and revise the MVP if these hypotheses fail.

## Acceptance evidence and review

Before: the roadmap contained a short problem statement and named candidate tools only. After: explicit workflow, four candidate personas, evidence requirements, primary references, non-goals and falsifiable hypotheses. The problem-research deliverable is documented; R02 reproducible comparison and R03 interviews remain open. No benchmark, adoption, customer, or security certification is asserted.
