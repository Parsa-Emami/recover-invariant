# R13 independent reproduction protocol

Status: readiness infrastructure only. Zero verified independent participants. Automated CI, maintainer runs and AI reviews cannot satisfy independent acceptance.

## Clean checkout (Linux, Python 3.11+, Git)

Use a fresh temporary directory, ordinary user permissions, no production data or credentials. Review source before execution. Clone the public repository, select the full 40-character commit supplied by the maintainer, and run the harness before other Python commands. Do not run inside an existing worktree or redirect the report into the checkout.

    git clone https://github.com/Parsa-Emami/recover-invariant.git recover-r13
    cd recover-r13
    git checkout --detach FULL_COMMIT_SHA
    git status --porcelain --untracked-files=all --ignored
    python3 -B reproduce.py > ../reproduction.json

Expected exit 0: exact positive, mismatch, missing backup, duplicate JSON key and nonfinite exponent cases, complete unit suite and dependency guard pass; clean checkout remains clean. Exit 1 means failure or inability to verify. Report records the actual commit and UTC timestamp, OS, Python and machine architecture (no name, hostname, paths or raw unexpected output). The harness does not establish who ran it. Its scope is offline checksum only, not proof of restore. Review JSON before sharing. Optional: run the benchmark as described in [benchmark.md](benchmark.md) afterwards, outside the acceptance harness.

## Independent acceptance criteria

Proposed minimum: two external testers who are not the author/maintainer, using separate environments, with consent to publish sanitized evidence. Record each actual run date, exact revision, platform, observed output and deviations; link report or issue. Ask testers to explain the difference between checksum and recovery proof, and reproduce at least one negative outcome without maintainer intervention. No fabricated participants, endorsements or copied CI logs. Maintainer verifies report consistency, fixes defects via PR and requests repeat execution on the corrected revision. Re-run for accepted R07/R10 product scope when available; offline reports alone do not close R13. Release acceptance also needs R03 discovery and all prior gates.

Use [independent reproduction issue form](https://github.com/Parsa-Emami/recover-invariant/issues/new?template=independent-testing.md) for sanitized non-security findings. Report vulnerabilities privately using [SECURITY.md](../SECURITY.md). Do not provide personal details, customer data, secrets or production logs. An optional pseudonym is sufficient; identity and independence must be reviewed by a maintainer rather than inferred from JSON.

## Maintainer evidence register

| Scope | Verified independent runs | State |
| --- | ---: | --- |
| Offline checksum | 0 | Awaiting external testers |
| Accepted live engine | 0 | Blocked by R07 |
| Stable release | 0 | Pending release acceptance |

CI performs a separate local clean clone and local archive smoke; it is automated reproducibility evidence only, not a user test or signed release.
