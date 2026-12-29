# CLI contract

Run `python3 check.py <fixture.json>` from the repository or pass the absolute path to `check.py`. Inputs are UTF-8 JSON objects up to 2 MiB. The [passing fixture](../examples/pass.json) and [finding fixture](../examples/finding.json) define the current project inputs. The default unversioned interface remains supported; the v1 contract is additive and separate from the planned R07 restore evidence.

| Exit | JSON status | Meaning |
| --- | --- | --- |
| 0 | ok | No findings |
| 1 | findings | One or more observations need review |
| 2 | invalid_input | Input could not be evaluated |

The output contains a `findings` array. The negative fixture demonstrates `checksum_mismatch`.

Run `python3 -B benchmark_suite.py --iterations 30` for the current four-workload suite. The older microbenchmark remains available. See [benchmark methodology](benchmark.md); results are machine-specific.

## Version 1 checksum contract

Use the explicit schema identifier `recover-invariant.checksum.fixture.v1` in input; exactly three fields are accepted: schema, backup_file (non-empty relative path without NUL), sha256 (64 lowercase hexadecimal characters). Paths are resolved relative to the fixture's parent by the existing evaluator. Unknown schema versions and unknown v1 fields fail closed; legacy fixtures without a schema retain the previous extra-field behavior. The schema key is now reserved. The 2 MiB bound, strict UTF-8, duplicate-key and non-finite rejection (including exponent overflow) still apply.

```sh
python3 check.py --output-version v1 examples/pass-v1.json
python3 check.py --output-version v1 examples/pass.json
```

Both emit `{"findings":[],"schema":"recover-invariant.checksum.report.v1","status":"ok"}` (whitespace is not a compatibility guarantee). Default output is still the original unversioned status/findings object, regardless of input version. Explicit v1 output includes its schema even for invalid fixture content. Existing exit codes 0/1/2 are unchanged. Invalid CLI arguments are argparse usage errors (stderr, exit 2, no JSON). Findings use the existing stable code strings. Neither report establishes recovery success; live restore uses a separate contract.

## Upgrade

Run this example from the repository root in a POSIX shell with `mktemp`. The temporary output belongs beside the source so the relative path to `backup.txt` still resolves. Never redirect over the input. The shell truncates a redirection target before Python reads it.

```sh
check_upgrade() (
    source_file=$1
    output=$(mktemp "$(dirname "$source_file")/.upgrade.XXXXXXXX") || exit 1
    trap 'rm -f "$output"' 0
    if python3 -B check.py --upgrade-fixture "$source_file" > "$output"
    then
        python3 -B check.py --output-version v1 "$output"
    else
        status=$?
        printf 'Upgrade failed (exit %s). Verification skipped.\n' "$status" >&2
        exit "$status"
    fi
)

check_upgrade examples/pass.json
```

The [synthetic fixture](../examples/pass.json) upgrades with exit 0. Only then does the second command read the new file and check the backup. It prints a v1 report with status `ok` and exits 0. The subshell removes the temporary output on exit. The original fixture remains unchanged.

In the same shell, try a temporary copy containing only the first byte of the synthetic fixture. This example deliberately exits 2.

```sh
(
    invalid=$(mktemp examples/.invalid.XXXXXXXX) || exit 1
    trap 'rm -f "$invalid"' 0
    head -c 1 examples/pass.json > "$invalid" || exit 1
    check_upgrade "$invalid"
)
```

An invalid input produces an `invalid_input` report on standard output with exit 2. The function discards that file and prints `Upgrade failed (exit 2). Verification skipped.` on standard error. Checking only whether the output is nonempty would mistake a report for a fixture.

Upgrade emits canonical v1 data without opening the backup. Review and remove extra legacy fields before migration to avoid silent data loss. Already-v1 input is idempotent. Unsupported versions fail. This local upgrade applies only to checksum fixtures.

## R11 local read boundary

The hardened offline CLI requires POSIX descriptor-relative open, O_NOFOLLOW and O_NONBLOCK (tested on Linux). Fixture symlinks and special files are rejected; backup paths may resolve to a regular file within the trusted fixture directory, but descriptor traversal never follows substituted symlinks. Backups larger than 64 MiB are rejected in this synthetic prototype; fixtures remain limited to 2 MiB. A detected file change during reading is invalid_input. Use ordinary user permissions and a trusted, non-concurrently-mutated fixture directory; this is not a sandbox against a hostile local account or mount changes. These are intentional security restrictions on the pre-1.0 interface.

See [installation](installation.md) and [troubleshooting](troubleshooting.md) for environment requirements and failure diagnosis.

## Inspect recorded restore drills offline

Run `python3 check.py examples/drill-evidence.json --drill-evidence`. The fixture
contains the JSON output lines, in order, from the [R07 PostgreSQL job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46578534035/job/142407625879)
and the [R10 Restic job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46357386207/job/141644545737).
The envelope uses `recover-invariant.drills.v1` with arrays `postgres` (positive,
corrupt, budget, interrupted) and `restic` (positive, missing, corrupt, budget).
Keep the Restic driver exit field. Remove only the Actions log timestamps.

This version accepts the PostgreSQL 17 and Restic 0.20.0 synthetic profiles and
the recorded failure shapes, with a two-minute timing limit. Exit 0 means all
eight observations are internally consistent, including cleanup and negative
controls. Exit 2 means missing, malformed or contradictory evidence. The checker
recomputes the expected 100-row Restic digest. PostgreSQL archive digests are
checked for syntax only. Reports cannot authenticate their origin, verify an
unseen archive, substitute for independent tests or prove production recovery.
The command never launches a database, opens a backup or contacts a service.

The [fresh drill workflow](../.github/workflows/restore-matrix.yml) loads only
the specified revisions of the two test harnesses. It rechecks OCI build
identity, image advisories, Restic distribution signatures and executable
coverage before using the fixtures. The collector expects exactly three
PostgreSQL reports, one interruption record plus its cleanup confirmation,
and four Restic JSON lines. It writes a combined bundle only after validation.
The source-only distribution remains offline. These optional tests do not
accept credentials, a remote database or an existing backup repository.

After the [December 29 scan](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52512712213/job/162462230282)
blocked the historical R07 image, the workflow applies a revision-specific
[build patch](../scripts/r07-alpine325.patch) to the isolated checkout.
It uses the official PostgreSQL 17 Alpine 3.25 digest, four hash-locked Alpine
updates, a non-root database UID, isolated temporary directories and no privilege
switching helpers in the final filesystem. The comparison of cold OCI builds,
full image scan, HIGH/CRITICAL threshold including unfixed issues, rootless
execution and cleanup checks all remain mandatory. Final-filesystem scans
cannot establish the safety of inherited image layers.

The [upstream prebuilt Restic 0.20.0 executable](https://github.com/Parsa-Emami/recover-invariant/actions/runs/52513902017/job/162466167747)
also failed the advisory policy. The CI-only rebuild uses the signed 0.20.0
source archive, pinned Go 1.27.5, x/net v0.64.0 and its required module
updates. The upstream signature authenticates the unmodified source archive
only. The custom binary is marked as a rebuild, scanned before use and never
distributed. The JSON field records the upstream semantic version. See the
job log for exact toolchain, module versions and executable digest.
