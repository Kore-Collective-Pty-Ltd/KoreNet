# NCD Put/Call Readiness Checkpoint

## 1. Scope and Data Examined

Scope: the R60 billion instrument and the three previously supplied Chase PDFs.
The recovered review checkpoint maps the Chase Full Pack to
`CHAS-NCD-USD-20260818-3AAEA02B`, and Parts 1 and 2 to
`CHAS-NCD-USD-20260813-094A8B99`. This PDF-to-instrument mapping has not been
re-extracted from the original PDFs in this continuation.

Authoritative records read: `korenet_crm.public.ncd_instrument_registry` at
`2026-09-22 11:44:33.435048+00:00`.
Correlation ID: `99b3d284-44bf-46d9-8f18-4f1eed8e0669`.
The connection reported `current_database() = korenet_crm` and
`transaction_read_only = on`. No instrument records were modified.

## 2. Data Limitations and Quality Issues

The exact-ID filename search, including ignored workspace folders, found no
original PDFs. Their clauses, signatures, amendments and current versions were
not independently reviewed during this continuation.

The selected JSON fields `put_notice_period`, `call_notice_period`,
`exercise_price`, `paying_agent` and `redemption_terms` returned null for each
record. This means unavailable in those selected fields, not proof that the
terms or an agent do not exist in the underlying documents or external systems.

## 3. Verified Findings

The following values are reproduced from the registry, not inferred from PDFs:

| ISIN | NCD ID | Amount (stored text) | Currency | callable | puttable | immediate_put |
|---|---|---|---|---|---|---|
| ZA0885973880 | AFRC-NCD-ZAR-20260921-20BCEEE0 | 60000000000.00 | ZAR | true | true | false |
| US6564970035 | CHAS-NCD-USD-20260818-3AAEA02B | 500000000 | USD | true | true | true |
| US4801994611 | CHAS-NCD-USD-20260813-094A8B99 | 500000000 | USD | true | true | false |

Each record's `status` field is `CERTIFIED`. Confidence: High for these database
values only. A registry status is not independent confirmation of exercisability,
counterparty acceptance, external registration or funds availability.

Follow-up browser verification on 2026-09-22 returned HTTP 200 and `found=true`
for each exact ISIN, matching the NCD IDs and all three option flags above:
[R60bn](https://ncd.korenet.cloud/registry/ZA0885973880),
[Chase 18 August](https://ncd.korenet.cloud/registry/US6564970035), and
[Chase 13 August](https://ncd.korenet.cloud/registry/US4801994611).
Confidence: High for the observed portal responses. This is cross-surface
consistency with the registry, not independent issuer or counterparty evidence.

## 4. Calculated Results

No financial amounts, exercise proceeds or settlement values were calculated.
The two parameterized lookup result sets were compared by `(ncd_id, isin)` and
matched exactly; a separate assertion required one result per requested ISIN.

## 5. Patterns and Anomalies

`puttable` and `immediate_put` differ on the R60bn and 13 August Chase records.
These distinct fields were preserved. No conclusion about their legal meaning
was drawn from their names alone.

Verified source defect: the long-form PDF generator printed both rights when
either `callable` or `immediate_put` was truthy, and the portal omitted `puttable`
from its PDF context. Confidence: High, based on the inspected code and focused
regression tests.

## 6. Inferences

The stored flags support representing both recorded holder rights in the
certificate. They do not alone establish that an exercise instruction is
complete or can be accepted today. Exercise readiness remains undetermined.

## 7. Unknowns and Additional Data Required

- Original current PDFs and any applicable amendments for clause-level review.
- Applicable exercise procedure, notice requirements, exercise amount or formula,
  authorized recipient and delivery method from approved terms or counterparty evidence.
- Evidence of acceptance or acknowledgement where required by that procedure.
- Deployment and authenticated production verification of the corrected software.

These are verification requirements, not assertions that the evidence is absent
outside this workspace. No conclusion about external registration is made.

The current [download handler](../../services/ncd-portal/app.py#L6763)
calls cleanup and, when a pack is missing, regeneration that can write back to
the registry. It was not invoked during this review: a newly regenerated pack
would not establish what the originally supplied PDFs contained. Original-file
access remains necessary for that comparison.

## 8. Methodology and Validation

Two parameterized, read-only queries selected the same records independently:
one with `WHERE isin = ANY(%s)`, the other with `WHERE ncd_id = ANY(%s)`.
Credential values and account details were not printed. The transaction was
rolled back.

Local changes:

- [Portal context](../../services/ncd-portal/app.py) now passes `puttable`.
- [PDF generator](../../services/ncd-portal/ncd_final_pack_pdf.py) renders each
  recorded right independently. The legacy `immediate_put` fallback applies
  only when the context has no `puttable` key; explicit false is not overridden.
- [Regression tests](../../tests/test_ncd_custody_certificate_gating.py) cover
  context wiring, flag combinations and actual rendered PDF text. Render tests
  use test-only data, suppress signatory/branding blocks and stop after the
  long-form certificate, without producing a transaction or submitting anything.

Focused verification: **256 passed** using Python 3.13 and pytest across custody
and option rendering, identifier search, single-instrument isolation, rollback,
audit evidence, and identifier-preserving regeneration tests.

Release state checked during this continuation:

- [Search PR 7675](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7675): merged.
- [CI prerequisite PR 7685](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7685): open;
  [Python 3.12 job](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35718008282/job/106713970521)
  failed the repository test ratchet. No test gates were bypassed.
- [Audit-evidence PR 7688](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7688): open with failed checks.
- The new option-rendering changes are local only; they are not included in those
  published PRs. No new build, production rollout or source-PDF regeneration was performed.

Follow-up: PR 7688 advanced to `c93dfa8efb8ebea9d1242e22c57cb39199fd47ad`.
Pre-commit now passes; the
[remaining guard failure](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/35723777540/job/106732457691)
is the test-key/baseline issue addressed by the still-open PR 7685. Its Python
matrix was running when checked. The published file list still excludes the
put/call renderer and its regression tests. Concurrent local edits were inspected
and the focused custody/PDF suite rerun: **26 passed**. Separate publication of
the local option corrections has not been explicitly approved.

## 9. Concise Conclusion

The registry records both holder rights for all three instruments, and the local
PDF path now preserves those flags accurately. Whether the R60bn document and
the three Chase PDFs are currently ready for put/call exercise cannot be
determined from the available data. Document-level and counterparty verification,
followed by human review, remain necessary before acting.

## Release Authorization Update

The owner subsequently instructed: "merge alll these changes and deploy".
This authorizes publication and merge of this NCD correction; it does not
replace the build workflow's exact confirmation or the production runbook's
signed approval and confirmation controls.

PRs 7675, 7685 and 7688 are now verified merged. The put/call correction was
isolated on main commit `c085799406e8ef37537a256b1d514d491a01f884`, excluding
unrelated changes in the shared checkout. Pinned pre-commit hooks passed after
mechanical formatting of the PDF module, and the exact candidate passed all
**256 focused tests** again. Publication, build and rollout outcomes must be
recorded separately; these test results are not deployment evidence.
