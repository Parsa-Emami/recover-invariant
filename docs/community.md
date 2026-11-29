# Community and contribution lifecycle

Status: pre-release offline prototype. Community infrastructure is available; external participation is not yet demonstrated.

## Start here

Read [installation](installation.md), [contributing](../CONTRIBUTING.md), [governance](../GOVERNANCE.md) and [product status](status.md). Pick a bounded task, comment before starting and wait for scope clarification when necessary. No production data, root permissions or paid services required for offline work.

| Task | Scope | Acceptance |
| --- | --- | --- |
| [#29](https://github.com/Parsa-Emami/recover-invariant/issues/29) | Good first issue: safe fixture migration docs | Demonstrate success/failure without replacing source |
| [#30](https://github.com/Parsa-Emami/recover-invariant/issues/30) | Good first issue: cross-directory CLI regression | Exact output/exit for both contracts |
| [#31](https://github.com/Parsa-Emami/recover-invariant/issues/31) | Help wanted: external reproduction | Actual consented sanitized independent report |

These are maintainer-created tasks, not user reports. Check live issue status before working. The two first issues are intentionally small and do not change runtime security boundaries. The third invites volunteers without counting any response in advance.

## Contribution lifecycle

1. Open an issue with actual problem, exact revision, synthetic reproduction and acceptance criteria. Do not post vulnerabilities publicly.
2. Maintainer triages scope, duplicates, risk and priority; agree on a bounded task before implementation.
3. Fork/branch from current main, make a focused change, include tests and English docs when needed.
4. Open a PR using the template; report actual commands, outcomes, known gaps and security/license impact. Disclose substantial AI assistance; the submitter owns verification and rights to the contribution.
5. Maintainer reviews code, architecture, security and regressions, requests fixes and resolves review threads. No bypass for a first contribution or urgent request.
6. Merge only after applicable checks pass. Link PR and issue, record outcome; close only when acceptance criteria are met, or document why work is declined/deferred. Reopen on reproducible regression.

## Triage playbook

| Category | Handling |
| --- | --- |
| Suspected vulnerability or private data | Stop public reproduction; direct reporter to SECURITY.md and minimize exposure; do not repeat sensitive material |
| Reproducible defect | Apply bug; record revision, expected/observed results, severity and acceptance test |
| Documentation | Apply documentation; verify commands and scope |
| Feature | Apply enhancement; require actual user problem and evidence; defer unrelated scope |
| Small bounded task | good first issue when no sensitive data, privileged setup or major architectural decisions are needed |
| External help | help wanted; state exact evidence sought |
| Missing reproduction | Request sanitized details; leave unresolved or close with reason if unavailable, allow reopen |
| Duplicate/out of scope | Link canonical issue or explain rationale; close respectfully |

Triage security and correctness before new features. Review the queue when capacity permits (suggested weekly); do not automatically close stale issues or auto-merge. A public issue is not a security advisory or verified customer demand.

## Feedback and evidence

Use [feedback template](https://github.com/Parsa-Emami/recover-invariant/issues/new?template=feedback.md) for synthetic usability observations. R03 interviews require actual consent and anonymized notes; R13 requires verified independent runs following [the protocol](independent-testing.md). Do not scrape or contact people unsolicited. Share the public contribution link in relevant communities only where invited or permitted; do not buy engagement or claim an endorsement.

Record actual public issue/PR links, accepted changes and consented independent evidence. Maintainer tasks, CI, bots and AI reviews are not external community engagement. Baseline before R17: zero public non-PR issues found via repository issue listing, zero verified independent testers in the register. R17 added three maintainer tasks. External contributor and independent report counts remain unverified/zero verified respectively; do not infer total contributor count from an issue listing. R17 remains Partial until actual public feedback is triaged.
