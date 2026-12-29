# R10 · Experimental local Restic adapter

Status: candidate only; R07 acceptance is still blocked. No production integration or merge approval claimed. Baseline [c7287ad](https://github.com/Parsa-Emami/recover-invariant/commit/c7287adce93e2e9201722b2336ebd9a359de3a0d).

## Scope and contract

Python 3.11+ and a trusted, operator-installed Restic executable (BSD-2-Clause; [upstream](https://github.com/restic/restic)). No Python dependencies or mandatory cloud service. Ubuntu 24.04 distro package is used in CI; exact installed version is logged, not claimed pinned. Review OS package advisories and upstream license before production acceptance. No credentials, existing repository, path, backend URL or arbitrary command flags accepted. The adapter creates an encrypted repository with a random ephemeral password in a private temporary directory, generates 100 canonical rows, backs them up, checks repository data, appends a synthetic event, restores into a fresh private directory, verifies exact bytes and removes only its temporary directory. Corruption modifies only a pack in that disposable repository. This is not a backup scheduler or arbitrary production restore. Trusted local host, trusted executable and private directory assumed; hard kill may prevent cleanup.

    python3 restic_adapter.py --case positive
    python3 restic_adapter.py --case missing
    python3 restic_adapter.py --case corrupt
    python3 restic_adapter.py --case budget

JSON schema: recover-invariant.restic.report.v1; status ok/findings/invalid_input maps to exit 0/1/2. Results include case, stable finding codes, Restic version, integrity result, restore exit, measured restore-and-verify milliseconds, exact row match/count/digest, synthetic watermarks/gap, and cleanup. Unavailable observations are null. Successful recovery requires exact bytes and verified cleanup; negative cases return 1. A 60-second synthetic data gap is not a production RPO measurement. The budget case defaults to zero seconds; other cases default to 60. Override with --max-gap-s (integer 0–86400); the measured synthetic gap is compared against that budget, not the scenario label. No raw tool output, path, secret, or data rows are emitted.

## Before / after, reviews and acceptance

Before: R02 comparison script demonstrated file backup tools in a separate draft. After: isolated reusable local adapter, explicit versioned evidence, strict command boundary, no ambient cloud credentials or proxy, timeout, bounded restored-file comparison, four actual integration cases and 18 mock/unit regression tests. No existing required checks or workflow permissions changed. Review exact hosted logs before making any execution claim. R07 security acceptance, external feedback, package advisory review and integration with the accepted product remain pending; keep this PR draft until those gates are satisfied. No waiver of the R07 image scan.

Second review: compare observed synthetic gap against a bounded explicit budget (rather than a hard-coded scenario result), fail closed on directory traversal errors, and verify report schema/status/budget in the live driver. Added two regression tests. The tool's version output is trusted local executable output, not untrusted repository content.

First corrected live run (dad13eba) measured positive recovery at 716 ms and passed missing-snapshot rejection; corruption fixture setup failed with local_execution_failed. Restic-created packs can be read-only, so the next change makes only an owned synthetic pack temporarily owner-writable and restores its original mode before the integrity check. Re-run required; do not claim success for the earlier corrupt case.

## R11 follow-up

Add a cooperative SIGTERM/KeyboardInterrupt path that records interruption and attempts cleanup, plus regression tests for interrupted execution and additional ambient credential selectors. Hard kill and host failure cannot guarantee cleanup. A read-only advisory job installs the same distro package class, logs version and executable digest and scans its Go binary with Trivy v0.70.0 (HIGH/CRITICAL including unfixed findings, no exceptions). Package version can differ across jobs; exact matching and complete OS/dependency review remain acceptance prerequisites. Scanner failure is not a clean result. No R10 acceptance claimed.

Scanner review: earlier fs scan returned success but logged zero language-specific files; it did not demonstrate Go binary analysis. Change to rootfs scanning and explicitly require a gobinary result in JSON. No zero-coverage result can satisfy acceptance. Earlier [live run](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46255764190/job/141323895527) passed all four scenarios after interruption handling change, positive restore 716ms; [scan log](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46255764190/job/141323895756) is inconclusive, not a clean scan.

## Remediation candidate: upstream Restic 0.20.0

The coverage-corrected [rootfs scan of Ubuntu Restic 0.16.4](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46256005292/job/141324631882) actually analyzed its Go binary and failed: 26 HIGH, 2 CRITICAL (Go 1.22.2; CVE-2024-24790 and CVE-2025-68121 among findings). Reject that package for acceptance. Evaluate the official [v0.20.0 release](https://github.com/restic/restic/releases/tag/v0.20.0) instead, using the exact linux_amd64.bz2 asset SHA-256 from GitHub release metadata: 0ccd9fa7885074a24603b051e01bf9bd8b5e45d6a1791e9d9887e9e9372107f7. Both jobs verify the same compressed bytes before execution/decompression and record executable hash/version. Release metadata integrity is not independent maintainer signature verification; that gate remains open. Rootfs scanner coverage and HIGH/CRITICAL policy are unchanged. Candidate only, no installation on a user machine and no merge or waiver.

## Signed Restic download

Both the live-test and advisory jobs verify the published Restic 0.20.0 SHA-256 manifest against the [full primary OpenPGP fingerprint documented by Restic](https://restic.readthedocs.io/en/stable/020_installation.html#official-binaries). The installer requires one good signature and the expected signed digest for the pinned Linux amd64 compressed asset before it decompresses or runs the binary. It verifies the signature in an isolated keyring. This is evidence about the upstream executable, with product integration, platform licensing, and independent acceptance still pending.
