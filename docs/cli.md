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

```sh
python3 check.py --upgrade-fixture examples/pass.json > examples/upgraded.json
python3 check.py --output-version v1 examples/upgraded.json
```

Use a new file in the same directory; never redirect over the source fixture. Upgrade validates and emits canonical v1 data, does not read the backup, does not verify its checksum, and never modifies the input. Extra legacy fields must be explicitly reviewed/removed before migration (no silent data loss). Already-v1 input is idempotent; unsupported versions fail. On invalid input, upgrade emits a v1 invalid_input report and exits 2; check the exit before using its output. No network API is introduced. This contract applies only to local checksum evidence; R07 integration and product-wide compatibility remain open.

## R11 local read boundary

The hardened offline CLI requires POSIX descriptor-relative open, O_NOFOLLOW and O_NONBLOCK (tested on Linux). Fixture symlinks and special files are rejected; backup paths may resolve to a regular file within the trusted fixture directory, but descriptor traversal never follows substituted symlinks. Backups larger than 64 MiB are rejected in this synthetic prototype; fixtures remain limited to 2 MiB. A detected file change during reading is invalid_input. Use ordinary user permissions and a trusted, non-concurrently-mutated fixture directory; this is not a sandbox against a hostile local account or mount changes. These are intentional security restrictions on the pre-1.0 interface.

See [installation](installation.md) and [troubleshooting](troubleshooting.md) for environment requirements and failure diagnosis.
