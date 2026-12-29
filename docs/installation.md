# Installation and quickstart

## Supported scope

RecoverInvariant main is an offline, pre-release checksum proof of concept. Use Linux, Python 3.11 or later and Git; CI currently exercises Ubuntu 24.04 with system Python. POSIX descriptor-relative opens, O_NOFOLLOW and O_NONBLOCK are required. Native Windows is not supported by the current file boundary; WSL2 is a possible Linux environment but has not been independently validated. No pip packages, database, account, paid service or root permissions are required. No production data.

## Install from source

Review the code before running it, use a normal user, and record the exact revision.

```sh
git clone https://github.com/Parsa-Emami/recover-invariant.git
cd recover-invariant
git rev-parse HEAD
python3 --version
python3 -B check.py --output-version v1 examples/pass-v1.json
```

Expected exit 0 and JSON with status ok, empty findings and schema recover-invariant.checksum.report.v1. The command verifies bytes, not restorability.

```sh
python3 -B check.py --output-version v1 examples/finding.json
```

Expected exit 1 and finding checksum_mismatch. This is an intentional negative example, not an installation failure. In scripts, capture the expected nonzero exit explicitly. Invalid fixture content exits 2. See [CLI](cli.md) and [troubleshooting](troubleshooting.md).

Run the full local tests with `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v`. See [independent testing](independent-testing.md) for a fresh-clone protocol that must precede any commands that create files in the checkout. See [benchmark methodology](benchmark.md) for performance measurements.

## Update and uninstall

Use a new clone or fetch and check out a reviewed full commit SHA. Do not automatically migrate or overwrite fixtures; [migration](cli.md) emits a new file. Uninstall by removing only your own checkout after preserving any needed local reports and fixtures. No daemon or system service is installed.

There is no accepted binary or stable release yet. The local archive smoke test is not signed release verification; do not install an unreviewed draft artifact. PostgreSQL and Restic experiments are in separate draft PRs and are not dependencies of this quickstart. See [product status](status.md).
