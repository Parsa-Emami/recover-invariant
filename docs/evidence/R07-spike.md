# R07 · Synthetic PostgreSQL restore engineering spike

**Draft; not live-tested.** Baseline [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc). This experimental Go standard-library command is not a production release and does not satisfy R07 until a real rootless Podman run is independently recorded. R02/R03 and R04/R05 acceptance remain open. SQLite, Prometheus, Restic and UI are out of this spike.

## Before / after

Before: Python checksum-only proof of concept. After: a separate Go orchestrator with a digest-constrained local PostgreSQL image, two isolated disposable containers, generated fixtures, logical pg_dump/pg_restore, measured recovery duration after target startup and verified health, synthetic source/restored watermark gap, row assertions and cleanup checks. It adds mocked runner regression tests and a Go test step without changing existing Python or security gates. No actual restore or measured benchmark is claimed from mocked tests.

## Run and acceptance

Requires an unprivileged Linux account, functioning rootless Podman with delegated resource controls, and an operator-reviewed official PostgreSQL image already present by digest. Review licenses, provenance and container advisories first; do not use unreviewed images. The tool never pulls. It accepts only the official Docker Hub image path with an exact SHA-256 digest. On the supported host supply the reviewed reference as IMAGE, then run:

    work="$(mktemp -d)"
    go build -o "$work/recover-drill" prototype/r07/main.go
    "$work/recover-drill" --image "$IMAGE"
    "$work/recover-drill" --image "$IMAGE" --corrupt-archive
    rm -- "$work/recover-drill"
    rmdir -- "$work"

Positive: exit 0, exact row match, health pass, measured RTO, 60-second synthetic data gap, verified cleanup. Negative: exit 1, restore_failed and verified cleanup; no RTO success claim. Also run a zero data-gap budget and verify exit 1; capture actual versions and the full JSON (no raw records). These are expected outcomes, not measured results. Do not infer production RPO from synthetic event timestamps. Record image manifest/version and host details. For the live acceptance gate inspect leftovers under the unique label, including interruptions; never prune unrelated resources.

## Review and residual risk

No shell, no host mounts, no published ports, rootless required, network none, digest-pinned local image, no automatic pulls, per-command and overall timeout, capped output, no raw logs, fixed SQL, unique names and ownership labels checked before removal. Trust authentication is confined to the network-isolated disposable container and synthetic data. Local Podman runtime, host and reviewed image remain trusted; host race conditions, hard-kill and runtime failure can prevent cleanup. Report failure rather than claiming success. The existing Python CI and dependency checks remain required; Go spike explicitly has no third-party module and CI checks the standard-library-only dependency graph and race-enabled tests. Live container advisory review and actual integration tests are still required before merging R07.

## Hosted live experiment

The separate R07 live workflow runs the positive, corrupted archive and zero-gap-budget cases on a GitHub-hosted unprivileged runner, verifies their machine-readable evidence and checks for leftover labelled containers. The official PostgreSQL 17 Bookworm tag is resolved once to an exact digest and logged; the experiment is synthetic and does not constitute independent image attestation/advisory review. Go vet and CodeQL Go analysis are added. Do not accept R07 until actual workflow results, image review, dependency-phase acceptance and independent review are recorded. No test result is claimed by this change itself.
