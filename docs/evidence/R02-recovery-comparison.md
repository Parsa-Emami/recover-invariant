# R02 · Synthetic recovery comparison

## What was tested

The [protocol](../research/R02-comparison-protocol.md) uses the same sorted
100-row CSV in all five probes. The clean restore must return those exact
bytes with a final timestamp of 6000, while the source keeps row 101 at
6060. The resulting 60-second difference is built into the fixture.
The SHA-256 of the export is
`0c2625a812bf7e2f58f689dbef30c9b7edf5df9b7d62970ce1051fbc49f79a1d`.

[GitHub Actions on 8c0bc7e](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521322247)
ran each file and database case three times. The logs retain UTC start
and finish times, actual tool identities, synthetic checks and cleanup.
All six file trials and six database trials removed their private work areas.
The [separate Velero record](../research/R02-velero.md) covers PVC recovery,
including the failed and repeated trials.

| Probe and evidence | Valid restore and verification, ms | Missing input | Interrupted attempt |
| --- | --- | --- | --- |
| [Restic 0.16.4](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521322247/job/162491203365) | 659, 669, 675 | Exit 1, no rows | SIGKILL after 22, 40, 16 of 1,024 markers |
| [Borg 1.4.5](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521322247/job/162491203365) | 538, 536, 537 | Exit 2, no rows | SIGKILL after 1, 5, 15 of 1,024 markers |
| [PostgreSQL 16.16 logical archive](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521322247/job/162491202849) | 26, 25, 23 | Exit 1, no table | COPY cancelled after 50 staged rows, exit 1, zero committed rows |
| [pgBackRest 2.50 on PostgreSQL 16.16](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521322247/job/162491202849) | 1651, 1707, 2577 | Exit 75 | Exit 63 before the control file became visible |
| [Velero 1.19.0](../research/R02-velero.md) | [7010, 7010, 7016](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52523291574/job/162497891736) | FailedValidation | Restore controller stopped during provisioning |

The file and database probes ran on two GitHub-hosted Ubuntu
24.04 jobs with four CPUs and ext4 temporary storage. The file runner had
16,078,396 KiB of memory, the database runner 16,367,500 KiB. The Ubuntu
Restic package was `0.16.4-2ubuntu0.24.04.3`. It is only a comparison
reference, separate from the rebuilt Restic binary in the product drill.
The logical probe also rejected three corrupted headers with exit 1 and
no restored table. Valid commands exited 0. The successful source and
archive invariants are checked before each logical trial is accepted.

## Interpretation and limits

* Restic and Borg reproduce the bytes of a file export. Both can leave an
  incomplete destination on interruption. Prepare a separate restore target,
  validate the whole intended file set and keep it out of service until then.
* The single-transaction logical restore rolled back the cancelled COPY.
  This observation covers the chosen schema and transaction boundary only.
* A pgBackRest restore recovers an entire physical cluster. The recorded
  interval includes server startup, recovery and a SQL health query. It
  depends on matching cluster binaries and WAL. Absence of a control file
  in the interruption case is one check, not proof of arbitrary crash safety.
* Velero additionally requires a storage backend, bound volume, mounted
  data and a ready reader. An interrupted provisioning attempt says nothing
  about interruption in the middle of a storage write.

These are separate layers with different start conditions and costs.
Do not rank the tools by the raw intervals, infer a production objective,
or adopt an MVP from the fixture. R03 interviews and R13 independent runs
are still required. Reproduce commands and environment checks from the
[comparison workflow](../../.github/workflows/r02-comparison.yml) and
[PVC workflow](../../.github/workflows/r02-velero.yml).
