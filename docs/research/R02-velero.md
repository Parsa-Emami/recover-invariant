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

## Hosted observations on 2026-12-29

The [initial job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52517632473/job/162478745093) exited 1. Velero could not enumerate cluster role bindings during backup initialization. Cleanup succeeded. The next revision granted only the missing list operation on that resource in the disposable cluster.

The [successful job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52519108177/job/162483726151) at [62c0a07](https://github.com/Parsa-Emami/recover-invariant/commit/62c0a075dd00be7d71adfad34a1bdd279e916e5e) ran `python3 -B scripts/r02_velero.py` from 12:22:30 to 12:24:44 UTC. Ubuntu 24.04.5 reported four CPUs, AMD EPYC 9V74, 16,367,500 kB memory and ext4 storage. The job verified kind 0.33.0, kubectl 1.35.8 and Velero 1.19.0. The [trial configuration](https://github.com/Parsa-Emami/recover-invariant/blob/62c0a075dd00be7d71adfad34a1bdd279e916e5e/scripts/r02_velero.py) and log give all five image digests, the local S3 endpoint, commands and timestamps. All 109 logged command exits were zero. The negative outcomes below are controller phases observed after the requests were accepted.

| Trial | UTC start–finish | Missing backup | Interrupted restore | Fresh PVC and Ready reader | Restore and validation |
| --- | --- | --- | --- | --- | ---: |
| 1 | 12:23:32–12:23:56 | FailedValidation | Failed | Completed | 6.876 s |
| 2 | 12:23:56–12:24:19 | FailedValidation | Failed | Completed | 6.875 s |
| 3 | 12:24:19–12:24:42 | FailedValidation | Failed | Completed | 6.904 s |

All three restored files matched the 100 expected rows and SHA-256 `0c2625a812bf7e2f58f689dbef30c9b7edf5df9b7d62970ce1051fbc49f79a1d`. The final restored timestamp was 6000 UTC seconds. Each source retained row 101 at 6060, a synthetic 60-second gap. All interruptions occurred during PVC provisioning. Cleanup confirmed removal of the test cluster. These readings cover this runner and workload only.

A [repeat on 75341f3](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52520463026/job/162488321975) also passed all nine cases and confirmed cleanup. Its three positive validation intervals were 6.820, 6.842 and 6.791 seconds. A [subsequent run on 8b88468](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52521626190/job/162492234409) exited 1 when the first interrupted restore did not reach a terminal failure phase within 210 seconds. The claim remained pending and cleanup succeeded. Deleting one server pod allowed a replacement to start during shutdown. The revised trial waits for both pending resources, scales the test server to zero, verifies that no server remains, then requires a distinct replacement and the original terminal failure checks.
