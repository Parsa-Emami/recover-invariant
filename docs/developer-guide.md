# Developer guide

## Repository map

| Path | Responsibility |
| --- | --- |
| check.py | CLI arguments, bounded JSON read and structured result |
| contracts.py | Fixture/report v1, legacy compatibility and non-mutating upgrade |
| engine.py | Relative-path containment and streaming checksum |
| safe_files.py | Descriptor checks, size limits and mutation checks |
| benchmark_suite.py | Synthetic isolated workers and regression comparison |
| reproduce.py | Clean-checkout automated evidence, not independent approval |
| tests/ | Unit, boundary and CLI regression tests |
| scripts/ | Dependency guard, legacy microbenchmark and local release builder |
| docs/ | User guides, ADRs, evidence, static Pages |
| .github/workflows/ | CI, CodeQL, performance, reproduction, draft release |

## Development workflow

Use Linux/Python 3.11+, a feature branch, small changes and a PR. No new runtime dependencies without license and advisory review. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s tests -v
python3 -B scripts/check_dependencies.py
python3 -B docs_check.py
git diff --check
```

For performance changes run the [benchmark](benchmark.md) and preserve raw reports. For reproduction use a separate clean checkout and [R13 protocol](independent-testing.md). Review code, architecture, security and regressions; keep evidence attached to the actual revision. Main requires Local tests and Dependency and secret checks. The solo-maintainer ruleset does not require an approving reviewer; independent acceptance still applies to stable release. Never bypass a failed gate.

## Documentation maintenance

Update CLI contracts when behavior changes, roadmap when acceptance evidence changes, and changelog for user-visible changes. Keep public Pages content in sync with main, not draft branches. The documentation validator checks local relative Markdown file references and HTML links/anchors, and runs exact CLI examples against checked-in fixtures. It does not crawl external sites or prove accessibility conformance. Run it before PR submission. See [contributing](../CONTRIBUTING.md), [engineering rules](../RULES.md), [threat model](threat-model.md) and [security](../SECURITY.md).

## Release preparation

The non-publishing [R15 release rehearsal](release-readiness.md) builds reproducible source artifacts, checksums and a scoped CycloneDX SBOM; signing is confined to trusted main. R13 verified a local archive smoke, not signatures. Do not create tags or publish releases until the roadmap release gates are satisfied. R15/R16 must verify provenance, SBOM attestations, archive integrity and accepted product behavior.
