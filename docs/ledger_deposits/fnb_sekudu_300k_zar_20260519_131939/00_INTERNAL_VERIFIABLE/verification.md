# Verification - FNB ZAR 300k (Daniel Sekudu)

## Pack type: INTERNAL VERIFIABLE LEDGER

INTERNAL KORENET LEDGER PACK ONLY. Not a bank deposit slip, POP, or SWIFT confirmation. Bank POP and statement line required before external verification.

### Verify row hash
Canonical pipe fields: see `runbook.md`. Expected `row_sha256`: `4c1c60ed6362cf2bd125f4ec32a6aeb55b312c6ee997a4ca5476fc355b1f877b`

### Verify files
Recompute SHA-256 of each file; compare to `manifest.json`.

### Bank evidence (required)
| Item | Status |
|------|--------|
| POP / receipt | MISSING |
| Statement line | MISSING |
| Method | UNSPECIFIED |
| Approval ref | UNSPECIFIED |

### Bank reference on file
`Kore Collective for ledger beneficiary`

### Signature (optional)
Operator name / role / date / PGP fingerprint
