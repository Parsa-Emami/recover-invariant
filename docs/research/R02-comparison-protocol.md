# R02 · Comparative experiment protocol

Baseline: [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc).
The [initial file-recovery run](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46250068309/job/141306081528) covers three Restic and three Borg trials. It does not close R02 or establish comparative performance.

See the [five experimental results and trade-offs](../evidence/R02-recovery-comparison.md).

## Common workload and observations
Use only generated, non-sensitive data in a disposable environment. Generate a deterministic 100-row event table with ordered integer IDs, integer UTC timestamps and known values; export sorted canonical rows and their SHA-256 digest. Record the exact tool version, image digest or package version, OS, CPU/RAM, storage type, configuration, start/end timestamps and exit codes. Take a backup, append one synthetic event after the backup, restore to a fresh target, compare the exact restored rows and latest timestamp to the pre-backup and post-backup expectations, check health, then remove only experiment-owned resources. Run a positive restore, corrupted/missing archive case, and an interrupted restore; do not repair source data. Repeat three times per case for initial engineering evidence; do not infer production guarantees.

| Reference | Local experiment | Version reference (not installed version) | Trade-off to verify |
| --- | --- | --- | --- |
| PostgreSQL pg_dump/pg_restore | Custom-format archive and restore into fresh DB; canonical rows and health SQL | [18 documentation](https://www.postgresql.org/docs/18/app-pgrestore.html) | Logical snapshots, not physical cluster/PITR |
| Restic | Local repository containing canonical exported rows; backup, check --read-data, restore to new directory; hash and inspect restored rows | [repository guide](https://github.com/restic/restic/blob/master/doc/045_working_with_repos.rst) | File recovery is not DB readiness |
| Borg | Local repository using supported 1.4 CLI; create archive, check --verify-data, extract into empty directory; compare canonical rows | [1.4.5 check](https://borgbackup.readthedocs.io/en/stable/usage/check.html) | Archive verification versus semantic recovery |
| pgBackRest | Local disposable PostgreSQL cluster plus separate local repository; stanza/check, full backup, stop target, restore into a separate empty data directory; start and query | [user guide](https://pgbackrest.org/user-guide.html) | Physical/WAL recovery, configuration and version compatibility |
| Velero | Disposable local Kubernetes cluster and synthetic namespace/PVC; backup, restore to distinct namespace or disposable target, verify PVC data and application readiness | [1.19 restore reference](https://velero.io/docs/v1.19/restore-reference/) | Cluster-resource and volume recovery; requires storage backend |

Record actual commands, exit codes, exact versions, and per-case results in evidence files; include failures. Workloads differ in layer (file, database, cluster); compare evidence quality rather than presenting timings as like-for-like. Never use a production cluster, credentials or customer data. Archive checks are not a substitute for restore. The linked observations apply to their GitHub runner only. Independent acceptance remains open.

## Before / after and next gate
Before: candidate tools listed without an experiment. After: explicit common fixture, negative scenarios, version and evidence requirements, and primary references. Review the protocol against actual tools, execute each supported workflow from a clean environment and document trade-offs before marking R02 complete. R03 can collect interview evidence independently, but final product decisions depend on results.

## Executable first comparison

`scripts/r02_file_comparison.py` and the dedicated R02 workflow execute real Restic and Borg backup, integrity check, restore, exact byte validation and missing-snapshot rejection three times per tool, using the same 100-row canonical export and a later event. Versions, SHA-256, monotonic restore-and-validation duration, synthetic gap, failure exit and cleanup are emitted to the run log. For the interruption trial, a separate snapshot in the disposable repository
holds the same export and 1,024 small generated marker files. The harness
stops its own restore only after the first marker appears. It requires both
a child exit due to SIGKILL and a strictly incomplete set of marker files.
The interrupted target is never reused. A fast completion, failure before
writing anything or a changed input invalidates the trial. This measures
a file-set interruption, not corruption within a file or database recovery.
Use Ubuntu 24.04 packaged Restic and the SHA-256 pinned Linux x86-64
[Borg 1.4.5 reference](https://github.com/borgbackup/borg/releases/tag/1.4.5).
The Borg 1.2.8 package used in early trials is outside this reference.
Keep exact versions with each observation. These are local comparison
tools only. The project does not ship their binaries. A digest match
checks the selected download and is not an independent signature review.

## Physical restore experiment

Run `python3 -B scripts/r02_physical.py` as a non-root user on a disposable
Ubuntu test host with PostgreSQL 16 server and client tools plus pgBackRest
on PATH. Each trial creates a private local socket, two database directories
and an independent file repository. The process checks for a missing backup,
interrupts an active restore before pg_control is visible, then restores into
a fresh directory and verifies the promoted database and exact ordered rows.
The interval includes startup and SQL checks. File-only times measure a
different operation. The absence of a control file does not prove arbitrary
crash safety. Never supply credentials, production backups or cluster paths.

## Logical restore experiment

Run `python3 -B scripts/r02_logical.py` as a non-root user with PostgreSQL
16 server and client tools on PATH. Each run uses three new private,
socket-only clusters. The script restores a custom-format archive, rejects
a missing file and an invalid archive header, and cancels a separate
single-transaction data restore. A trigger in the interruption target
waits on row 51 after observing the first 50 staged rows. The cancellation
must leave zero rows there. The clean restore must contain precisely the
original 100 rows. The separate source must retain row 101.

The opt-in `--loopback` fallback uses an ephemeral local SCRAM account on
127.0.0.1 only for hosts unable to bind Unix sockets. The hosted test uses
the default socket. No existing cluster or account is needed.
