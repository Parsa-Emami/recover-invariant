# R15 release readiness — publication blocked

The current scope is an offline source-only proof of concept. This procedure rehearses a beta package, not a public beta. No Git tag, GitHub release, registry upload or production claim is authorized. The former automatic tag-triggered draft release workflow is replaced on main by a non-publishing workflow; historical revisions are not retroactively changed. Do not tag old commits.

## Reproduce source artifacts

Linux, Git, Python 3.11+. From a reviewed checkout:

    python3 -B scripts/check_dependencies.py
    python3 -B release_artifacts.py v0.0.0-beta.1
    python3 -B release_artifacts.py v0.0.0-beta.1 --verify "$(git rev-parse HEAD)" --verify-source
    (cd dist && sha256sum -c SHA256SUMS)

Output: a Git-tree source archive, a CycloneDX 1.6 SBOM scoped to the first-party offline source application, and a strict SHA-256 manifest. The builder accepts stable numeric versions and beta.N identifiers only for local packaging; neither authorizes publication. It refuses an existing output directory, unexpected artifact files, noncanonical or unsafe tar entries, and duplicate SBOM keys. Gzip timestamp/name normalized; exact Git revision, version and compatible Git/Python/zlib toolchain are required for byte reproducibility. SBOM includes source SHA, archive digest and a deterministic UUIDv5 serialNumber bound to that revision/version/digest; zero third-party Python runtime packages under the dependency guard. It does not inventory the host OS, interpreter, CI tools or rejected draft live adapters. Validation checks the generated project-specific profile, not full independent CycloneDX JSON Schema certification. Checksum and profile consistency alone do not authenticate the source; the attestation verifier and independently trusted SHA are needed.

## Signing rehearsal

PR jobs are read-only and test packaging from two checkouts. The trusted main job has only contents:read, attestations:write and id-token:write. It builds its own reviewed source, creates SLSA provenance and CycloneDX attestations for the same archive, verifies signer workflow, main ref, source digest and predicate type using GitHub CLI, compares the signed SBOM predicate with the local SBOM, and checks a tampered archive is rejected. From R18, the trusted rehearsal runs on each main push and attaches its verified archive, SBOM and checksum manifest to the Actions run for 30 days. It never creates a release. See [GitHub attestation guidance](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) and [verification flags](https://cli.github.com/manual/gh_attestation_verify). Actual signing and verification must be recorded from a trusted main run; PR success alone is not signing evidence. Rehearsal attestations are public metadata in this public repository; no private data included.

## Release gates (fail closed)

| Gate | Current evidence / status |
| --- | --- |
| R02–R05 research/spec/architecture | Incomplete; real comparisons and interviews pending |
| R07 accepted engine and image advisory | [Patched candidate passed the advisory and rootless restore checks](evidence/stable-readiness-20261130.md); product acceptance remains open |
| R08/R10/R11 product contracts/integration/security | Partial; upstream Restic executable signature and binary scan verified, with product integration and platform review pending |
| R12 performance | Offline synthetic only |
| R13 independent acceptance | 0 verified independent testers |
| R14 documentation | Offline scope ready; accepted live-engine guides pending |
| Release artifact integrity / provenance | Rehearsal only; exact hosted evidence required |
| Public beta | BLOCKED; no publication path in current workflow |
| Stable | BLOCKED; separate R16 acceptance and release review required |

Reintroduce a publishing path only through a reviewed PR after all applicable gates, actual independent evidence, explicit version/scope approval, tag and release identity protection, signed-artifact verification and compatibility/security support policy. No automatic conversion of a rehearsal to a release. See [roadmap](../ROADMAP.md), [status](status.md) and [security reporting](../SECURITY.md).

See [R16 blocker register, support and rollback policy](stable-release.md). The actual R15 source-only signing evidence is recorded in [R15 review](evidence/R15-review-20261129.md).

R16 adds optional exact decompressed Git archive comparison against a trusted local commit, used in CI, and bounds inspected tar member count and declared regular-file size. Local consistency alone can still be forged by recalculating hashes; use the trusted source check and cryptographic attestations. The verifier assumes a trusted local workspace; it is not an untrusted archive extraction sandbox.
