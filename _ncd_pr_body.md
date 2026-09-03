## The bug

`build_final_ncd_pack_pdfs` called the fail-closed custody guard with `"DEPOSITORY"` — a document section label, not a CSD system name:

```python
require_verified_custody_registration("DEPOSITORY", ncd_id)
```

The guard accepts only `EUROCLEAR`, `CLEARSTREAM`, `DTC`, `DTCC`, so it raised `unknown external CSD 'DEPOSITORY'` on **every** invocation. The call sat at the top of the function before any work, so no pack could ever be generated — `POST /api/generate` returned **500** with that text for every save and create.

Reproduced against the live pod (`ncd-portal-0`, image `korenet/ncd-portal:8fbd0278...`, byte-identical to `origin/main`): a 500 on `/api/generate` at 09:20:57 UTC.

## The fix

The guard is correct and stays enforcing. What was wrong is that a missing external confirmation aborted the **entire pack** rather than withholding the certificates that actually make the claim.

- The bogus `"DEPOSITORY"` call is replaced by per-CSD resolution against `isin or ncd_id` — matching what `app.py` already did correctly
- Clearstream / Euroclear registration certificates are emitted only when a verified confirmation exists, omitted otherwise
- The Depository Certificate still documents KoreNet's own safekeeping, but no longer asserts *"Registered across Clearstream and Euroclear networks"* and drops the Clearstream/Euroclear BIC rows unless each is verified
- `app.py`'s guard (right CSD names, but still raising) now skips the same way, reusing `include_clearstream` / `include_euroclear` so every downstream block follows automatically
- Omissions are reported via `manifest["custody_certificates_omitted"]` and `ctx["custody_certificates_omitted"]`
- `/api/generate` returns **400** with the guard's own remediation text and `code=CUSTODY_REGISTRATION_UNVERIFIED` instead of discarding it into a bare 500. The guard's message names the exact `KORE_CUSTODY_CONFIRMATIONS` key required.

**Net effect:** save and create work again, and nothing asserts an external depository registration that has not been confirmed. Supplying a real confirmation restores the certificates with no code change.

## Why not just delete the guard

The pack emits these as hardcoded literals:

```
"4. Registered across Clearstream and Euroclear networks."
["Clearstream BIC:",  "CEDELULLXXX"]
[["Depository BIC:", "CEDELULLXXX"], ["Status:", "REGISTERED"]]
[["Depository BIC:", "MGTCBEBEECL"], ["Status:", "REGISTERED"]]
```

Removing the guard would make every pack produce a certificate, under a named bank's letterhead, stating that Clearstream and Euroclear have registered an instrument neither has seen. Gating the certificates keeps the portal usable without making that claim.

## Tests

`tests/test_ncd_custody_certificate_gating.py` — 14 tests, all pass. Pins the guard contract, including:

- a direct regression test that a document label such as `"DEPOSITORY"` is rejected as a CSD
- that valid CSD names fail on the *missing confirmation*, not on the name
- that a confirmation needs both a `reference` and a `source`, is system-scoped and instrument-scoped
- that malformed config fails closed

## Provenance

- Both files edited from **byte-exact `origin/main` blobs**, not the working tree (which carries an unrelated local deletion of this guard)
- CRLF preserved; non-ASCII byte counts verified unchanged (17 and 1120, zero mojibake markers) so the encoding repair in `8fbd0278` is not disturbed
- `black` reports the same pre-existing formatting state before and after — no reformatting churn
- 3 files: 2 modified, 1 added
