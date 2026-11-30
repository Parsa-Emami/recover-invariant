# Architecture

The CLI parses one local JSON document and delegates to a deterministic project-specific evaluator. Findings are serialized as structured JSON on stdout. Exit status allows local scripts and CI to distinguish pass, findings and invalid input.

The repository uses synthetic fixtures at two boundaries. Unit tests call the evaluator, while process tests run the checked-in CLI. No product server or cloud service is required for these paths.

The first integration planned for the product is described in [R07](../ROADMAP.md). Planned stack includes Go, PostgreSQL, rootless Podman, SQLite and Prometheus. [ADR 0001](adr/0001-local-evidence.md) records the offline boundary for the proof of concept.

R08 adds a separate contracts.py boundary for versioned checksum fixtures, reports and migration; the evaluator remains independent. The local CLI retains legacy defaults. The planned live restore contract is separate.

## Current execution flow

1. check.py opens a bounded regular fixture through safe_files.py, decodes strict UTF-8 JSON and rejects duplicate keys and nonfinite numbers (including exponent overflow).
2. contracts.py validates the explicit v1 contract or preserves legacy parsing; migration returns canonical fixture data without reading the backup.
3. engine.py resolves the path within the trusted fixture directory and uses descriptor-relative reads through safe_files.py, hashing at most 64 MiB and checking metadata changes.
4. check.py emits the selected JSON contract and exit 0/1/2. Usage errors emit argparse stderr instead.

No server, database, telemetry or remote storage is used by main. Benchmark and reproduction harnesses are separate tooling. R07 and R10 are candidate architectures, not shipped components. See [status](status.md), [threat model](threat-model.md) and [developer guide](developer-guide.md).
