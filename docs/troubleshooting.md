# Troubleshooting

Use only synthetic evidence, normal user permissions and a trusted local directory. Never disable security controls to make a check pass.

| Symptom | Meaning and action |
| --- | --- |
| Exit 0 / ok | Bytes matched the expected checksum; this is not a successful restore. |
| Exit 1 / checksum_mismatch | Check the expected SHA-256 and that the intended synthetic backup was selected. Do not replace the expected digest merely to hide unexpected changes. |
| Exit 1 / backup_missing_or_outside_fixture_directory | Check the relative path, existence and containment within the fixture directory. Do not point to a file outside that directory. |
| Exit 2 / invalid_input | Check UTF-8 JSON, duplicate keys, finite numbers, schema, types, lowercase 64-character digest, permissions and platform support. |
| Exit 2 with usage on stderr | Invalid CLI arguments; check help with python3 check.py --help. No JSON is promised for usage errors. |
| Fixture or backup rejected | Fixture must be a regular file, not a symlink; backup must be a regular in-root file. Limits: 2 MiB fixture and 64 MiB backup. A file changing during a read can be rejected. |
| Clean checkout reproduction fails | Clone afresh; even ignored files such as Python caches invalidate this check. Save reproduction JSON outside the clone. |
| Benchmark regression | Compare on the same runner and workload, inspect raw timings and repeat with a documented explanation. Never suppress the gate. |
| PostgreSQL image scan fails | The R07 candidate is blocked; do not treat runtime isolation or a passing restore as a CVE fix. |
| Restic experimental adapter | Not shipped on main; use its draft evidence only. Signature and product acceptance remain open. |

For a non-security issue include the full revision, Linux/Python versions, command, expected and observed exit, and sanitized synthetic JSON in the [bug template](https://github.com/Parsa-Emami/recover-invariant/issues/new?template=bug.md). For suspected vulnerabilities use [private reporting](../SECURITY.md). Do not post credentials, production backups, absolute customer paths or personal data.
