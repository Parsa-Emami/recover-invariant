# R02 · Disposable Kubernetes recovery experiment

This opt-in [workflow](../../.github/workflows/r02-velero.yml) runs on a standard Ubuntu 24.04 GitHub-hosted runner for same-repository pull requests touching the experiment. It uses a new single-node kind cluster and a private kubeconfig in a temporary directory. It accepts no cluster name, storage address, credentials, fixture paths or workload parameters. The [trial](../../scripts/r02_velero.py) logs command exits, UTC times, tool and image pins, hardware, restore phases, hashes and cleanup. Review the job before recording any outcome. There is no independent acceptance claim.

## Method

1. Create a synthetic namespace, a local persistent volume and claim, and a reader pod. Write 100 ordered CSV rows. Row N contains N, timestamp N × 60 in UTC seconds and a zero-padded synthetic event name.
2. Use Velero file system backup with Kopia. Require a completed PodVolumeBackup. Append row 101 after backup.
3. Reject a request referencing a nonexistent backup. For the interruption case, withhold the destination volume, wait for an active restore with a pending claim and restart only the disposable server pod. Require a failed restore and an unbound destination.
4. Restore into a new namespace with a distinct local volume. Require a completed PodVolumeRestore, reader readiness, all 100 original rows byte for byte, UTC second 6000 and a 60-second gap to the unchanged live source. Repeat all three cases three times.
5. Delete only the randomly named kind cluster and its temporary workspace.

The interrupted case tests controller interruption during provisioning. It cannot demonstrate crash safety during data transfer. This single-node local storage experiment does not exercise cloud storage, CSI snapshots, database consistency, production recovery time or an independent failure domain. Compare evidence quality across tools. File, database and cluster timings cover different operations.

## Reviewed tools and boundaries

The Ubuntu runner supplies Docker and Python. The workflow checks SHA-256 digests for [kind 0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0), [kubectl 1.35.8](https://dl.k8s.io/release/v1.35.8/bin/linux/amd64/kubectl.sha256) and [Velero 1.19.0](https://github.com/velero-io/velero/releases/tag/v1.19.0). Runtime images are digest-pinned in the script. Kubernetes, kind, Velero, the [AWS plugin 1.15.0](https://github.com/velero-io/velero-plugin-for-aws/tree/v1.15.0) and [S3Mock 5.2.3](https://github.com/adobe/S3Mock/tree/5.2.3) are Apache-2.0 projects. The reader uses the upstream BusyBox 1.38.0 musl image (BusyBox GPL-2.0-only, musl MIT). No third-party binaries or images are redistributed here. Inspect upstream advisories and image provenance before refreshing any pin.

The cluster contains only generated test objects. Kind uses its normal nested node container. Velero needs node filesystem access for [volume backup](https://velero.io/docs/v1.19/file-system-backup/). It uses a dedicated service account with cluster metadata reads and writes confined to test namespaces. The S3 endpoint is a cluster-only emulator with disposable data. Its SDK identifiers are inert literals. The workflow supplies no account credentials, uses no external storage and grants no GitHub write access.

Run offline checks with `python3 -B -m unittest discover -s tests -p test_r02_velero.py -v`. These validate fixture, isolation and installation contracts. Live evidence requires the dedicated runner job.
