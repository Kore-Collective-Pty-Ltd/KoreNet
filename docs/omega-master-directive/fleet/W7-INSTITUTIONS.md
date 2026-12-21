# W7-INSTITUTIONS — bank-core-gateway `institutions.json` tenantVaultId fix

Wave-7 correction of the stale BIC-derived `tenantVaultId` values flagged in
`W6-DESK-RECON.md` §4.1. `services/bank-core-gateway/` files only; no commit;
`member-bank-roots.json` and other config untouched.

## Derivation rule found

No generator exists. `institutions.json` was committed once
(`59c5ed7389 feat(bank-core-gateway): connector-gateway service`) and is
hand-maintained; `gateway/app.py` only reads it (lines 31, 97, 144, 229–230,
281, 324, 330). The file's own convention, consistent across every BIC-backed
entry:

```
tenantVaultId = <BIC>-TENANT        (uppercase BIC, e.g. ABSAZAJJ-TENANT)
account vaultId = <tenantVaultId>-ACC-<accountKey>
```

All 10 stale members have `"accounts": {}`, so only the `tenantVaultId`
string needed changing — no derived account vaultIds were affected.
(Non-BIC entries `emirates-islamic` and `ubs` use slug values and were left
untouched.)

## Entries fixed (old → new)

| Institution key | Old tenantVaultId | New tenantVaultId | New BIC (member-bank-roots.json) |
|---|---|---|---|
| african-bank | AFRIZA21-TENANT | AFRCZAJJ-TENANT | AFRCZAJJ |
| discovery | DISCZAJ2-TENANT | DISCZAJJ-TENANT | DISCZAJJ |
| grindrod | GRIDZAJ1-TENANT | GRIDZAJJ-TENANT | GRIDZAJJ |
| ithala | ITHAZAJJ-TENANT | ITHLZAJJ-TENANT | ITHLZAJJ |
| postbank | SBZAZAJP-TENANT | POSCZAJJ-TENANT | POSCZAJJ |
| sarb | SRBPZAJP-TENANT | SARBZAJP-TENANT | SARBZAJP |
| sasfin | SASFZAJ1-TENANT | SASFZAJJ-TENANT | SASFZAJJ |
| tymebank | TYMEZAJ1-TENANT | CBZAZAJJ-TENANT | CBZAZAJJ |
| ubank | UBANZAJ1-TENANT | UBANZAJJ-TENANT | UBANZAJJ |
| zerobank | ZERBZAJJ-TENANT | ZERMZAJJ-TENANT | ZERMZAJJ |

Exactly 10 entries drifted — matches the wave-6 correction count; verified
by cross-checking every institution key against `member-bank-roots.json`
`bic` values (52 institutions, 49 member roots).

## NEEDS-OWNER

| Institution key | institutions.json | member-bank-roots.json | Conflict |
|---|---|---|---|
| **barclays** | `BARCGB22-TENANT` | `BUKBGB22` | Same unresolved drift documented in W6-DESK-RECON §3: registry/runbook evidence supports BUKBGB22 (`BAP-BUKBGB22-…` pairing, `RB-PAIRING-COMPLETION-KORE-001`), while deployed namespace `bank-barcgb22`, `config/accounts/barclays.yaml` and `config/banks/barclays.yaml` support BARCGB22 — which is what `institutions.json` carries. W6 left the member uncorrected; per that decision the gateway value was left as-is pending the owner's BIC ruling. If the owner rules BUKBGB22 authoritative, this becomes `BUKBGB22-TENANT`. |

## Verification

- `institutions.json` re-parsed: valid JSON, 52 institution entries.
- Post-fix drift check vs `member-bank-roots.json` (`<bic>-TENANT`): only
  `barclays` remains — intentionally, per NEEDS-OWNER above.
- `git diff`: 10 insertions / 10 deletions, one `tenantVaultId` line per
  entry; no accounts, keys, or other fields touched.
- No commits made; no files outside `services/bank-core-gateway/` and this
  report modified.
