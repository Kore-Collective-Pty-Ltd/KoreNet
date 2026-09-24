# Capitec Branch Audit

Date: 2026-04-27

## Summary

Capitec routing has been corrected in the shared rail path and in the main direct Nkeza and release workflows. The remaining `450105` references are now split across two practical buckets:

1. Intentional legacy-alias code and tests that should remain until alias support is removed.
2. Historical/generated evidence artifacts that should not be bulk-rewritten.

## Fixed In This Pass

- Shared rail normalization:
  - `korenet_infrastructure/banking_rails/capitec_connector.py`
  - `korenet_infrastructure/banking_rails/rail_dispatcher.py`
- Main direct Capitec workflows migrated to `470010`:
  - `execute_capitec_100m_zar_nkeza_production.py`
  - `execute_capitec_nkeza_900m_final_settlement.py`
  - `execute_capitec_nkeza_100m_final_settlement.py`
  - `execute_capitec_nkeza_payments_comprehensive.py`
  - `execute_capitec_0_zar_test_nkeza_production.py`
  - `execute_900m_zar_capitec_comprehensive_release_workflow.py`
- Infrastructure baseline migrated to `470010`:
  - `korenet_infrastructure/genesis/real_genesis_executor.py`

## Remaining Live Code To Review

After the additional cleanup passes, the Capitec-specific live-code sweep is complete.

The only remaining `450105` reference in active code is:

- `korenet_infrastructure/banking_rails/capitec_connector.py`
  - This is intentional legacy-alias support so older payloads are normalized to `470010`.

## Intentional Legacy-Alias Tests

These references are expected because they verify that the connector accepts and normalizes the legacy code:

- `tests/test_capitec_branch_normalization.py`

The large shared infrastructure test file still has three legacy branch fixtures tied to settlement-pack generation:

- `tests/test_korenet_infrastructure.py`

Those fixtures were not rewritten in this pass because the file is too large for reliable patching through the current edit path. They should be migrated in a dedicated follow-up if the generated pack baseline is intended to reflect the universal branch.

## Historical / Generated Artifacts

These hits reflect prior outputs and evidence packs, not active code paths:

- `capitec_nkeza_900m_final_1759938468/execution_summary_1759938468.json`
- `capitec_nkeza_100m_final_1759938584/execution_summary_1759938584.json`
- `capitec_nkeza_100m_final_1759938438/execution_summary_1759938438.json`
- `deployments/sovereign_evidence/swift_banking/settlement_packs/*`
- `omniview_godmode_12month/*.json`
- `omega_omega_prime_infinity_output/*.json`
- `sa_payments_*/*.json`
- `logs/*.json`
- `docs/certificates/*.txt`
- `Quarantine/*.txt`

These should generally be left unchanged unless you are explicitly regenerating the artifact set.

## Out-Of-Scope Suspicious References

Non-Capitec surfaces that had contained `450105` were reviewed separately rather than bulk-changed under the Capitec sweep:

- Mercantile references were reviewed separately and aligned to the repo's tested infrastructure config (`LISAZAJJ` / `450905`).

## Validation Performed

- `tests/test_capitec_branch_normalization.py` passed after the shared normalization fix.
- `py_compile` passed for the updated Capitec direct workflows across all cleanup batches.
- `py_compile` passed for `korenet_infrastructure/genesis/real_genesis_executor.py`.
- Final scoped live-code grep reduced remaining `450105` hits to the intentional Capitec alias map plus test and historical artifact surfaces.