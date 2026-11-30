# Stable release evidence — 2026-11-30

## PostgreSQL candidate

The [R07 draft](https://github.com/Parsa-Emami/recover-invariant/pull/16) keeps PostgreSQL on major version 17. [PostgreSQL 17.12](https://www.postgresql.org/docs/17/release-17-12.html) was the supported minor version at review time.

| Linux amd64 image | High | Critical | Result |
| --- | ---: | ---: | --- |
| Official Alpine 3.23, `833be86fa9cb…` | 32 | 1 | Rejected |
| Official Alpine 3.24, `e80acae3f110…` | 32 | 1 | Rejected |
| Official Debian 13, `e711be2c7ff6…` | 98 | 2 | Rejected |
| R07 patched Alpine 3.24, local image ID `93793342e4a88a79e04630d11dd40d21f7b8461fabad6e3cfe2f492ec9a9c8a1` | 0 | 0 | Trivy 0.70.0 scanned Alpine packages and the gosu Go binary; exact image ID verified |

The first three scans were run locally with Trivy 0.70.0 and a database updated on 2026-11-30. The rejected Alpine images still carried the older libxml2 and the gosu binary built with Go 1.24.6. The candidate installs the signed Alpine `libxml2 2.13.9-r5` package and rebuilds gosu 1.20 from its pinned upstream source with Go 1.27.4. It verifies the pinned downloads and rebuilt binary, builds without network access, and scans the saved image before running PostgreSQL. The scan covered the selected package and Go binary and included unfixed High and Critical findings. This gate covers vulnerabilities identified by the scanner and its database on that image.

On [candidate 819a2ad](https://github.com/Parsa-Emami/recover-invariant/commit/819a2ad9b68afd022d0d837872ec20c1dc452b32), [the hosted job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46357065370/job/141643518862) confirmed rootless Podman 4.9.3 and PostgreSQL 17.12.

| Synthetic case | Exit | Observed outcome |
| --- | ---: | --- |
| Successful restore | 0 | Exact row match, health check passed, 1,761 ms recovery duration, 60 s synthetic gap and verified cleanup |
| Corrupted archive | 1 | `restore_failed` and verified cleanup |
| Zero gap budget | 1 | `synthetic_rpo_budget_exceeded` and verified cleanup |
| SIGTERM during backup | 1 | `backup_failed` and `interrupted` with verified cleanup |

The [first patched run](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46356787327/job/141642639580) also passed the image gate and three restore cases. The builds produced different local image IDs. Each job scanned the exact image it used. Byte reproducibility of the full derivative and attestations for a distributable image remain open.

## Restic candidate

[PR #19](https://github.com/Parsa-Emami/recover-invariant/pull/19) verifies the upstream Restic 0.20.0 checksum manifest using the [documented OpenPGP fingerprint](https://restic.readthedocs.io/en/stable/020_installation.html#official-binaries) before decompressing or executing the pinned binary. The verified local Linux amd64 binary has SHA-256 `c109579d3a1a4d26094bef5400ac5645fceb1043414c05f51b8fb48272001c72`. Trivy inspected 89 packages in the Go binary and reported zero High or Critical findings. Four local synthetic cases passed, covering successful restore, missing snapshot, corrupt repository and exceeded synthetic gap budget, with cleanup verified in every case. Product integration and platform acceptance remain open.

## Acceptance remaining

The image evidence resolves the observed scan findings for the tested candidate. R07 remains a draft while product scope, integration, design review and independent acceptance are open. A distribution decision for the derivative requires reviewed license and provenance evidence.

[Issue #31](https://github.com/Parsa-Emami/recover-invariant/issues/31) has yet to receive an independent report. R03 needs three consented interviews. R13 needs independent reproduction by two people with sanitized observations tied to an exact revision and environment, plus live product evidence once the integration is accepted. The [register](../../release-readiness.json) also tracks release identity, exact final product artifacts, support and rollback policy.
