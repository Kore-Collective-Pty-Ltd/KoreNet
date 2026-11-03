# estate unit — tests and build path

This directory is the test surface for the `estate` unit (module registry
kind `module`), closing the `missing-tests` gap in
`estate/estate_gap_register.json`.

## Run

```bash
python -m pytest estate/tests -q
```

Only third-party dependency: `pytest`.

## What is covered

`test_estate_smoke.py` exercises the estate toolchain end-to-end:

- `Scripts/build_universal_estate.py`, `Scripts/build_estate_audit_sql.py`
  and `Scripts/rb_estate_deploy_wave_001.py` all pass `compile()` — the same
  check the builder's `SYNTAX_VERIFIED` state runs (satisfies the matrix
  `build` column for this unit).
- Runbook parameter validation is fail-closed:
  `load_parameters` / `require_identity` / `validate_intent` reject absent,
  malformed or out-of-scope input.
- Hash binding is real: every `manifestSha256` declared in
  `estate/wave-001-parameters.json` is recomputed from the manifest on disk,
  every declared `imageDigest` is checked against the immutable digest pinned
  in the runbook, and `render_unit_manifest` rejects forbidden/out-of-scope
  Kubernetes kinds.
- The SQL audit layer (`build_db` + `run_audit`) re-verifies the shipped
  estate artifacts into a throwaway SQLite database — verdict must be PASS
  with zero FAIL checks. No repository file is mutated.

## Build path

There is no compilable deliverable for this unit — it is the generated
artifact library. Its build pipeline is the regeneration path:

```bash
python Scripts/build_universal_estate.py     # JSON estate artifacts
python Scripts/build_estate_audit_sql.py     # SQL audit layer
```
