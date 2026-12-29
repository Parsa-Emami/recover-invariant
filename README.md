# RecoverInvariant

Verify backup integrity and produce reproducible recovery evidence.

**Status** Local proof of concept. See the [roadmap](ROADMAP.md) for product acceptance criteria and release status.

## Overview

SREs and database administrators need evidence that critical backups can be restored within recovery objectives.

## Quickstart

Requires Linux, Git and Python 3.11 or later. Use a system Python installation as an ordinary user. The core uses only its standard library and reads local files. See [installation](docs/installation.md) for platform and size restrictions.


```sh
git clone https://github.com/Parsa-Emami/recover-invariant.git
cd recover-invariant
python3 check.py examples/pass.json
python3 check.py examples/finding.json
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v
```

The second command deliberately exits with status 1 and reports `checksum_mismatch`. For versioned JSON use `python3 check.py --output-version v1 examples/pass-v1.json`; migrate legacy fixtures with `--upgrade-fixture` (see the CLI contract).

- [CLI contract and examples](docs/cli.md)
- [Architecture](docs/architecture.md) and [threat model](docs/threat-model.md)
- [Project rules](RULES.md), [roadmap](ROADMAP.md), and [contributing](CONTRIBUTING.md)
- [Security reporting](SECURITY.md) and [license](LICENSE)
- [Published documentation](https://parsa-emami.github.io/recover-invariant/)
- [Reproducible performance benchmark](docs/benchmark.md)
- [Independent clean-checkout testing](docs/independent-testing.md)

- [Troubleshooting](docs/troubleshooting.md), [developer guide](docs/developer-guide.md), and [known limitations](docs/status.md)

- [Release readiness and verification](docs/release-readiness.md)

- [Stable release readiness and support policy](docs/stable-release.md)

- [Community and starter tasks](docs/community.md) · [Governance](GOVERNANCE.md)
- [Continuous maintenance and CI health](docs/maintenance.md)

### Replay the restore evidence

Run `python3 check.py examples/drill-evidence.json --drill-evidence` to check
eight recorded PostgreSQL and Restic scenarios without a database or backup
client. See [CLI scope and source runs](docs/cli.md#inspect-recorded-restore-drills-offline).
