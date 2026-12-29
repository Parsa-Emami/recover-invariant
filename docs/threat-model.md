# Threat model

**Asset** Integrity of the evidence processed by RecoverInvariant and confidentiality of any input retained by the operator.

| Boundary | Failure mode | Current control |
| --- | --- | --- |
| File to CLI | Oversized, malformed or ambiguous JSON | Size limit, rejects duplicate keys and handles invalid input without echoing raw input |
| Evaluator to report | Identifiers or evidence accidentally disclosed | Use synthetic fixtures, inspect output before sharing and keep results outside Git |
| GitHub Actions | Untrusted contributions or dependency drift | Read-only PR jobs, full-SHA action pins and no mandatory product secrets |
| Build to release | Substituted or incomplete artifacts | SHA-256 manifest, draft workflow requests provenance and SBOM attestations; actual signature verification remains pending |

Run with synthetic data and ordinary user permissions. The prototype assumes the local fixture directory is controlled by its operator. Inputs provide observations and can omit evidence or misstate what happened; validation results do not establish provenance of input records. Real data connectors require a separate boundary review.

[R11 and the release checklist](../ROADMAP.md) track acceptance beyond these controls.

The R08 schema key is reserved: unknown versions and unknown v1 fields fail closed. Migration validates known fields without reading the backup; migration is not evidence of integrity. Versioned reports do not echo raw input or filesystem paths.

## R11 boundary review

| Threat | Control | Residual risk |
| --- | --- | --- |
| FIFO/device substituted for input | Nonblocking descriptor open, regular-file fstat, no final symlink | Device open itself can have effects; trusted local directory still required |
| Path replacement between resolution and read | Descriptor-relative traversal of resolved in-root path, O_NOFOLLOW on every component | Trusted root ancestry, mounts, hardlinks, same-account adversary not isolated |
| Oversized or changing file | 2 MiB fixture / 64 MiB backup cap, bounded reads, pre/post metadata comparison | Metadata checks are not cryptographic snapshot isolation |
| Malformed evidence | Strict JSON, seeded mutation regression corpus, stable errors | Mutation regression is not exhaustive fuzzing |
| R07 candidate | Rootless Podman, no network/host mounts, bounded commands, owned cleanup and exact image scan | Alpine candidate still has 32 HIGH / 1 CRITICAL findings; no waiver; independent acceptance pending |
| R10 candidate | Private synthetic repository, allowlisted env, no shell, bounded read, cleanup | Trusted executable, OS package advisories, forced termination, no production credentials |
| CI supply chain | Full-SHA action pins, dependency/secret check, CodeQL and active protected main | Release attestation and independent acceptance remain unverified |

R07 and R10 are draft candidates, not shipped components. Do not mark R11 complete until live security gates, interruption and independent review evidence are satisfied. Never suppress findings to obtain a green gate.

See [known limitations](status.md) for the distinction between main and draft candidate evidence. R13 confirms local archive checksums, not signed release provenance. No production data is supported by the current prototype.
