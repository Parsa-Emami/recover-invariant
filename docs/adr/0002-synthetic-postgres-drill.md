# ADR 0002 · Isolated synthetic PostgreSQL restore drill

**Status: Proposed**, pending R02/R03 and R04 acceptance. Baseline [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc).

## Decision
Keep the existing Python checksum CLI as an offline evidence checker. Prototype a separate Go standard-library command for the first live adapter. A command runner invokes local Podman with argument arrays (no shell), fixed SQL, digest-pinned locally available PostgreSQL image, unique drill-owned container names, timeouts and bounded synthetic inputs. Run rootless only, network none, no published ports, no host mounts, no privileged mode, explicit memory/PID limits and ephemeral data. Source and destination are distinct. Validate local SQL readiness, exact rows and application-level synthetic query. Clean up and verify absence after success and failure. Fail closed when runtime or evidence is unavailable.

## Alternatives
Host PostgreSQL: convenient but risks touching an existing instance and weaker isolation. Docker socket/remote API: introduces host privilege or remote boundary. Rootless Podman: local, no service socket required, but requires supported host user namespaces and cgroups. In-process fake restore: useful for unit tests but cannot establish R07 acceptance. UI, SQLite history and Prometheus metrics are deferred until core evidence is validated.

## Trust boundaries and failure behavior
The operator supplies and separately reviews/pre-pulls the official digest. Enforce local execution and reject mutable references; a digest verifies identity, not safety, provenance or patch status. Review container licenses and advisories before acceptance. Only synthetic SQL and data enter containers. Untrusted archives or real backups are explicitly out of scope. Avoid emitting raw stdout/stderr, preserve failure stage and evidence nullability, bound command duration. Cleanup must never be silently ignored; verify absence of only the uniquely named experiment resources. Hostile host user, process kill -9, container runtime compromise and hostile OCI content cannot be eliminated by this prototype; document recovery and residual risk. No main protection or scanner changes.

## Review gate
Before: ADR 0001 and brief architecture sketch. After: proposed live-adapter isolation, boundaries, alternatives and residual risks. Review the exact implementation and execute positive and negative drills on a rootless supported host before accepting this ADR. No live execution or independent security approval is claimed.
