# Verification - Internal ZAR 300k Ledger Pack (Daniel Sekudu / FNB)

## Status: BANK EVIDENCE INCOMPLETE

This pack is an **internal append-only ledger record** only. It is **not** bank proof.

### Verifiable today

1. Row integrity: recompute SHA-256 per `runbook.md` canonical string; compare to `row_sha256`.
2. File integrity: SHA-256 each file; compare to `manifest.json`.

### NOT verifiable yet

| Evidence | Status |
|----------|--------|
| Bank POP / deposit receipt | **MISSING** |
| Bank statement line | **MISSING** |
| Method | **UNSPECIFIED** |
| Payment purpose | **UNSPECIFIED** |
| Internal approval ref | **UNSPECIFIED** |

### Cross-check when evidence arrives

1. Amount = ZAR 300,000.00
2. Payee = Daniel Sekudu (FNB formatting allowed)
3. Account ends in **5498**
4. Reference matches: Kore Collective for ledger beneficiary
5. New append row only; new manifest version

### Signature (optional)

Name / Role / Date / PGP fingerprint
