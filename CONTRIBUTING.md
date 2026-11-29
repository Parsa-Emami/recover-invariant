# Contributing

Thank you for considering a contribution. RecoverInvariant is an offline pre-release proof of concept, not a production recovery service.

Start with [community tasks and triage](docs/community.md), [installation](docs/installation.md), [developer guide](docs/developer-guide.md), and [governance](GOVERNANCE.md). Comment on an issue before starting; keep PRs small and linked to acceptance criteria. Use English for public technical content, ordinary user permissions and synthetic data. Do not disclose employer/customer data, credentials or production evidence.

## Local verification

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v
python3 -B scripts/check_dependencies.py
python3 -B docs_check.py
python3 -B compatibility_suite.py
git diff --check
```

For performance changes follow [benchmark methodology](docs/benchmark.md). For independent testing, use a fresh separate checkout and [the reproduction protocol](docs/independent-testing.md). Automated output does not establish independent human acceptance.

## Pull requests

Explain the problem, scope, actual commands/results, remaining limitations and security/dependency/license impact. Disclose substantial AI assistance and verify all submitted work. Submit only code or material you have permission to contribute under the project's Apache-2.0 license. Preserve third-party notices; no separate CLA is introduced by this policy. Follow [engineering rules](RULES.md); review and CI must pass before merge. Add user-facing changes to [CHANGELOG.md](CHANGELOG.md). Do not bypass release gates. Report vulnerabilities privately via [SECURITY.md](SECURITY.md), and follow [conduct policy](CODE_OF_CONDUCT.md).
