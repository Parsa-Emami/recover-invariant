# R03 · User discovery (draft)

Baseline: [34e760ef](https://github.com/Parsa-Emami/recover-invariant/commit/34e760eff665f52ee73c677e61395be81220c5bc).
**Completed interviews: 0/3.** No participants, quotes, results or product validation are asserted.

Recruit three actual prospective users (DBA, SRE and platform/security engineer or a comparable mix). Ask permission to retain anonymized notes, avoid employer/customer identifiers and confidential recovery data, and use only the synthetic demonstration. Do not publish contact details. Record interview date, role category, consent, non-identifying observations, dissent and the decision supported.

## Interview guide
1. Describe the last backup validation or restore drill and how you determined it was usable.
2. Which failures did a successful backup job not detect? What evidence was missing?
3. How are RTO and RPO defined, measured and reviewed? What limitations apply?
4. Show or describe a sanitized report/workflow; what manual work remains?
5. Review the proposed synthetic recovery report: restore, logical invariants, measured duration, source/restored watermark and cleanup. Which fields are missing or misleading?
6. What deployment constraints would make an offline tool unacceptable? Would a CLI suffice, or is a UI demonstrably needed?
7. Would you repeat the clean-checkout demo yourself? What acceptance outcome would make it useful?

## Evaluation
Preserve counterexamples and contradictory feedback. Distinguish observations from interpretation. Compare each interview with the R01 hypotheses; mark supported, contradicted or inconclusive and record changes to R04/R05. The criterion is three real interviews and validation of the workflow/evidence format, not three positive opinions. Record independent demo results separately under R13.

Before: no interview plan or participant evidence. After: consent, interview and decision protocol. R03 remains open until real evidence is supplied.
