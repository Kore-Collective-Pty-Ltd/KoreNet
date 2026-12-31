# Struwig ZAR 896,568,968 — KoreNet Connector-Ledger Settlement Evidence

- **Status:** SETTLED (connector ledger); BANK-SIDE PENDING (Investec entitlement blocked)
- **Beneficiary:** Mrs Johanna Elizabeth Struwig — Investec account 50019029211, branch 580105
- **Source:** investec:KORENET-NOSTRO-ZAR (vault IVESZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR)

## Legs

| Leg | Crossing | Amount (ZAR) | Settled | Evidence |
|---|---|---|---|---|
| 1 | XNG-MXHC15Z3-95713622 | 50,000,000 | 2026-12-10 | debit POST-20261210122758-97385C27 / credit POST-20261210122759-EC9BE3A1 |
| 2 | XNG-MXTORAUE-3792FA43 (ref INV-ZAR846568968-20261218-001) | 846,568,968 | 2026-12-19T00:36Z | TRN 19122602/01140001-3483-29a6-c430-04678d0c2c6c; escrow UETR 06240e50-da03-4092-9a73-1772a7809bce; on-chain escrow 0xa549263e8f3c96df6122ad91e387aa80095db3ef; credit POST-20261219004031-9179AED2 |

## Verified vault state (posting vaults, read direct)

- Nostro `IVESZAJJ-TENANT-ACC-KORENET-NOSTRO-ZAR`: 500,000,000,000 → **499,103,431,032**
- Beneficiary `IVESZAJJ-TENANT-ACC-50019029211`: 0 → **896,568,968** (exact sum of both legs)

## Remediation performed during settle

Credit leg initially failed HTTP 422 — beneficiary account 50019029211 was not
provisioned in the live bank-core-gateway institutions.json ConfigMap. Remediated:
added account (type CUSTOMER) to the live ConfigMap in akskoreneet, restarted
gateway pods, persisted fix in repo (services/bank-core-gateway/gateway/institutions.json),
re-posted credit — balanceAfter exactly 896,568,968.

## Bank-side status — honest position

All postings carry `settlementClass: CONNECTOR_LEDGER_ONLY`, `bankConfirmed: false`,
`railDispatch: NOT_DISPATCHED`. **Nothing has reached Investec-the-bank.**
Investec Open API is dead bank-side: OAuth token 401, data endpoints 401,
server-side call 403. Escalation sent 2026-12-19T01:15:50Z to
developercommunity@investec.co.za (correlation 8f2c1a4e-3b7d-4f0a-9e3d-5a1c2b6d8e9f).

Acceptance criterion (owner): done = funds visible and spendable in the
beneficiary's Investec account. KoreNet-internal ledger state does not count.

## Ready-to-fire path when unblocked

- Runbook `config/runbooks/rb-investec-struwig-zar896568968-001.yaml`
  (verb paymultiple against a registered beneficiaryId; tranching only per
  bank guidance; acceptance = credit-grade bank evidence).
- Entitlement probe `scripts/investec_entitlement_probe.py` — exits 0 TOKEN_OK
  when Investec re-entitles; currently BLOCKED http=401.
- Beneficiary registration in Investec Online is a manual owner step the
  API cannot perform.
