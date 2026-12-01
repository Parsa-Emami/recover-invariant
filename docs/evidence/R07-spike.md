# R07 · Synthetic PostgreSQL restore engineering spike

**Draft.** Initial baseline [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc). This experimental Go standard-library command is not a production release and does not satisfy R07 until a real rootless Podman run is independently recorded. R02/R03 and R04/R05 acceptance remain open. SQLite, Prometheus, Restic and UI are out of this spike.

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

## PostgreSQL image remediation candidate

The candidate starts from the Docker Official PostgreSQL 17.12 Alpine 3.24 amd64 manifest `e80acae3f1109e8e4533618b594918936f2858c63afc7204c4773148a673add8`. It installs Alpine's signed, hash-pinned `libxml2 2.13.9-r5` package offline and rebuilds upstream [gosu 1.20 source at its exact commit](https://github.com/tianon/gosu/commit/29b939aa5bd4dc588af765b8248f6e39150d2565) with Go 1.27.4. Go and APK downloads are SHA-256 verified. The rebuild uses the upstream `go.sum`, verifies dependencies, compiles with network module lookup disabled, and checks the resulting binary against the recorded SHA-256. Podman builds with networking disabled from these inputs and the locally pulled base digest.

CI scans the saved image before any restore step using Trivy 0.70.0 with a fresh database and the unchanged High and Critical policy, including unfixed findings. The scan must identify the exact local image ID, Alpine package inventory, the patched `libxml2`, and the Go standard library in `gosu`. The live program checks the selected full image ID and candidate variant and forbids pulls during the drill. The restore job uses disposable network-isolated rootless containers and checks their cleanup. The SIGTERM test waits until the real source container reaches the backup boundary, stops the tool, and verifies a failure result with cleanup. The declared license of libxml2 is MIT and gosu source is Apache-2.0. This workflow retains its image in an ephemeral runner; public derivative distribution requires a reviewed license inventory, source notices, and release provenance.

The update is an engineering candidate. See the linked GitHub Actions run for measured results. R07 acceptance and a stable release require the remaining [product release gates](../stable-release.md) and [independent human validation](../independent-testing.md).


## Reproducible image gate

Before scanning or running PostgreSQL, the hosted job builds twice without cache from isolated build contexts with verified inputs and a fixed non-zero timestamp. The APK transaction uses the signed local package with no repositories configured and records its output in the build log. The runtime layer keeps the updated package database and omits the timestamped transaction log. It exports both builds as OCI layouts. The verifier recomputes the hashes and sizes of the manifest, config and every layer, then requires the manifest and config identities to match in both builds. The image scanned and used for the drill is the first of the matching builds. This gate checks OCI content on the current Linux amd64 toolchain. Public distribution, SBOM completeness and provenance signing are separate release gates.


Run the same four cases and image gate used by CI from a fresh candidate checkout as an ordinary user on Linux amd64 with rootless Podman, Python 3.11+, Git, curl and standard shell tools. Use an empty temporary directory and ensure no other R07 drill is running. The procedure downloads the pinned image and tools and uses only generated data.

    work="$(mktemp -d)"
    bash scripts/run_r07_acceptance.sh "$work"

A successful run prints the verified OCI manifest, exact advisory scan result and all four case outcomes. Report the checked out commit, platform, Podman version, image digests, outcome and symptoms of any failure. Review logs for local paths or sensitive details before sharing. See the [independent testing protocol](../independent-testing.md).
