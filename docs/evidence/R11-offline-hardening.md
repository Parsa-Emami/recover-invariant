# R11 offline hardening and acceptance boundaries

Baseline: [59f79cf](https://github.com/Parsa-Emami/recover-invariant/commit/59f79cf6de4d73cefb3ddb1bd74b1eb4a538db68).
Before: check-then-open file handling with potential substitution and unbounded checksum reads. After: regular-file descriptor checks, nonblocking opens, no-follow traversal, bounded backup reads, pre/post metadata comparison, explicit platform/size restrictions and 11 new regression tests (including 1,000 seeded JSON mutations). Legacy successful regular-file fixtures retain output; fixture symlinks, nonregular files and >64 MiB backup inputs are now intentionally rejected. Internal backup symlinks still work after resolved-path containment and safe traversal.

Review: no new dependencies or workflow permission changes. Trusted directory/root ancestry, hardlinks, mount changes and same-account adversaries are out of scope; no claim of complete race isolation. Test results must be recorded from exact PR head. R07 and R10 stay separate; image and executable advisory gates are not waived. Active ruleset 28073780 requires Local tests and Dependency and secret checks, no bypass actors. This PR exercises ordinary protected merge, not an attempted unauthorized push.

See [threat model](../threat-model.md), [CLI](../cli.md), and [R10 status](R10-status-20261129.md). R11 remains Partial.
