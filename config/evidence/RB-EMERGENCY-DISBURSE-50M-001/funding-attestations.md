# Funding Attestations — RB-EMERGENCY-DISBURSE-50M-001

**Status: DRAFT — AWAITING EXTERNAL SIGN-OFF.** This pack records the three
external confirmations the runbook's `fundingAttestations` gate requires before
execute mode will run. Each section must be countersigned by the named party;
only then may its reference be supplied in `parameters.fundingEvidence`.

Runbook: `RB-EMERGENCY-DISBURSE-50M-001` (v1.1.0)
Prepared: 2026-12-20 · KoreNet Treasury Operations
Correlation: keygen seal `1b1f3ddf-64e4-496a-8857-42c2902d7f30`;
wallet `KORESAFE-BWMAIDEN-INF-20261219` (sealed same day).

---

## 1. Deutsche Bank custody desk — USDT vault funding confirmation

**Reference key:** `dbDeskConfirmationRef`

Confirms that vault `KORE-USDT-VAULT-20B-DEUTSCHE` is authorised and funded to
source the three crypto consolidation legs of this runbook:

| Leg | Amount | Asset | Destination |
|---|---|---|---|
| B3 | 5,000,000 USDT | USDT ERC20 | KORESAFE-BWMAIDEN-INF-20261219 (`0x55fe261306F50688D172654b0f0d077Ea934ea18`) |
| B4 | 10,000,000 USDT | USDT ERC20 | same |
| C1 | 25,000,000 USDT | USDT ERC20 | same |

**Total: 40,000,000 USDT** (contract `0xdAC17F958D2ee523a2206206994597C13D831ec7`,
Ethereum mainnet).

- [ ] Vault balance verified spendable ≥ 40,000,000 USDT (KoreNet read:
      12,240,000,000 USDT spendable on 2026-12-20 — desk to countersign)
- [ ] Destination wallet binding verified against sealed spec
      `config/vaults/koresafe-bwmaiden-infinity-wallet.yaml`
- [ ] No sanctions/AML holds on the destination address

Signed: ______________________________  Name/role: ______________________
Deutsche Bank custody desk · Date: ______________

---

## 2. Media Law Group IOLTA — attorney sign-off (Wells Fargo …8850)

**Reference key:** `ioltaAttorneySignoffRef`

Countersignature to `config/beneficiaries/mlg-iolta-inbound-instruction-20261011.md`
for the two inbound wire credits totalling **USD 24,777,777.77** to the
client-segregated IOLTA account (Wells Fargo N.A., acct …8850, routing
121000248, SWIFT WFBIUS6S):

| Leg | Amount (USD) | Purpose |
|---|---|---|
| A1-IOLTA-DREAMING | 7,777,777.77 | Dreaming In Colour — first draw against ALLOC-006 |
| A2-IOLTA-KORECOLLECTIVE | 17,000,000.00 | Kore Collective purpose-bound disbursement |
| B2-IOLTA-USD | 5,000,000.00 | USD-equivalent leg to IOLTA |

**Total: USD 29,777,777.77**

- [ ] Attorney acknowledges both credits and accepts them in trust capacity
- [ ] Sub-ledger / matter designations completed (see instruction doc)
- [ ] Receipt and re-characterization notification terms accepted

Signed: **Laura Ann Lavi, Esq.** — Responsible Attorney, Media Law Group Inc
Date: ______________ · Bar/license: ______________________________

---

## 3. Standard Bank — signature-account screening confirmation

**Reference key:** `standardBankScreeningRef`

Confirms screening clearance for the ZAR leg to the BW Maiden signature
account at Standard Bank:

| Leg | Amount | Rail | Destination |
|---|---|---|---|
| B1 | 5,000,000 ZAR | SAMOS | BW Maiden signature acct 10277185279 (SBZAZAJJ, NOSTRO-STD-ZAR-002) |

- [ ] Beneficiary account 10277185279 verified to BW Maiden signature mandate
- [ ] Sanctions/AML screening clear for the credit
- [ ] SAMOS settlement instructions accepted by Standard Bank desk

Signed: ______________________________  Name/role: ______________________
Standard Bank desk · Date: ______________

---

## Recording

Once each section is countersigned, record the reference values here and in
the runbook call:

- `dbDeskConfirmationRef`: ______________________________
- `ioltaAttorneySignoffRef`: ______________________________
- `standardBankScreeningRef`: ______________________________

*No leg may be described as funded, confirmed, or settled until the
corresponding external evidence exists. Declaration is not funding.*
