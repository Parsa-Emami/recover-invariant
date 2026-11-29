# R08 · Offline checksum contract review

Baseline [802ea61](https://github.com/Parsa-Emami/recover-invariant/commit/802ea61c78327ea9369231e26973e663d3d2584e).
Before: unversioned input/output only, no explicit migration mechanism. After: additive v1 fixture/report identifiers, strict v1 validation, explicit output selection, non-mutating migration, compatibility tests and docs. Default legacy output and exit codes preserved. The formerly ignored schema key is reserved, and upgrade rejects extra fields rather than silently losing them. No new dependencies, network listener, privilege changes or security gate changes.

Architecture: contract validation separated from the checksum evaluator, whose checksum logic is unchanged. Versioned checksum results cannot be confused with the live restore contract. Security: bounded reads, strict JSON decoding, fail-closed unknown versions, no raw error echo, existing local path containment. Trusted directory assumption and filesystem mutation limitations remain. Migration is not verification.

Test plan: existing 14 tests plus 22 new unit/process tests covering legacy and v1 inputs, report negotiation, findings, invalid versions and field types, malformed input, upgrade round trip, non-mutation and path containment. Record actual hosted CI and review at the PR head; no success claimed before execution. R08 offline slice can merge independently; overall R08 remains Partial until R07 is accepted and its contract is integrated. R09 UI remains gated by user feedback.

Second review: handle Python 3.11/3.12 symlink-loop resolution errors without leaking a traceback; test structured error and conflicting migration/output flags. The local trusted-directory assumption remains.
