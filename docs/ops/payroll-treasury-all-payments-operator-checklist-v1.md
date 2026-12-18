# Payroll + Treasury - All Payments Operator Checklist (v1)

Single ordered runbook covering **234-employee salary settlement**, **statutory remittance**, and **multi-bank treasury rails** (Standard Bank, Morgan Stanley, Barclays, international).

Correlation (employment contracts): `SCRIBE-EMP-CONTRACTS-f6c1bcdc-9c9b-4773-a2f6-d68a003e3bac`  
EMP201 PRN (TAC): `PRN-202606-D68A003E3BAC`

---

## Activation status (verified 2026-06-18)

| Bank | KoreNet ledger / vault | Bank-issued API creds in `koreconfigsa` | Outbound rail ready |
|------|------------------------|----------------------------------------|---------------------|
| **Morgan Stanley** `MSNYUS33` / `9401238847` | ACTIVE in `config/accounts/_bank_accounts_morgan_stanley.yaml` | **MISSING** (all `MORGAN-STANLEY-*` / `SOVEREIGN-SOV-MSNYUS33-*`) | **NO** - `AUTH_CREDENTIALS_MISSING` |
| **Barclays** `BARCGB22` / `90212744887707` | ACTIVE in `config/accounts/_bank_accounts_barclays.yaml` | **MISSING** (`BARCLAYS-CLIENT-ID`, `api-key-barclays-korenet-vip`, etc.) | **NO** |
| **Standard Bank** (ZAR payroll corridor) | Configured `STANDBANK_ZAR_CORRIDOR` | Operator must confirm corridor ACK secrets | **Pending bank ACK** |
| **Citibank** (USD hub) | Partial KV (`CITI-FEDWIRE-API-KEY`) | OAuth client id/secret **MISSING** | **NO** |

**Interpretation:** Accounts are **activated on the KoreNet sovereign ledger** (vault pairing, credit lines, portals). They are **not activated for live outbound bank API payment** until each bank issues OAuth/API credentials and `python tools/load_bank_credentials.py --bank <bank> --self-test` returns `CONNECTED`.

> Morgan Stanley is **not CashPro**. CashPro is Bank of America. MS uses **Treasury & Trade Solutions (TTS)** + **MS Banking API** (OAuth2 + optional mTLS, `pacs.008` only).

---

## Phase 0 - Compliance packs (done)

- [x] Global employment contracts (234)
- [x] SA Labour zip - 150 ZA (`sa-labour-za-2026-06-18.zip`)
- [x] SARS TAC zip - 150 ZA + statutory summary (`sa-tax-tac-2026-06-18.zip`)
- [x] Global INTL zip - 84 (`global-intl-2026-06-18.zip`)
- [x] EMP201 PRN assigned

### Phase 0 actions (operator)

*(mandatory: statutory regulator submissions — external authority act, role:
payroll compliance officer; resume automation: only when a reviewed
e-filing integration with delivery receipts exists — automation-gap:
SARS eFiling / DEL submission API integration — blocked on regulator API
access and authorised signatory credential delegation.)*

- [ ] Submit SA Labour pack to Department of Employment and Labour
- [ ] File EMP201 with SARS using TAC pack + fund remittance against PRN
- [ ] Archive split summary: `artifacts/employment-contracts/sa-labour-submission/split-submission-summary-2026-06-18.json`

---

## Phase 1 - Bank credential onboarding (blocker for USD/GBP/EUR legs)

### 1A Morgan Stanley (`MSNYUS33`)

**Request package:** `deployments/sovereign_evidence/credential_requests_20260618/MSNYUS33_BANK_CREDENTIAL_REQUEST.md`

**Contacts (from repo onboarding):**

| Role | Name | Email |
|------|------|-------|
| Relationship Manager | Alexandra Sterling | alexandra.sterling@morganstanley.com |
| Bank Officer | Abbas Baqueri | abbas.baqueri@morganstanley.com |
| RM mailbox | - | wealth.management@morganstanley.com |

**MS must issue:**

1. OAuth2 `client_id` + `client_secret`
2. API gateway key
3. Production + UAT base/auth URLs and scopes
4. mTLS client certificate (if mandated)
5. Confirmation of `pacs.008` initiation + `pacs.002` status

**Store in Key Vault `koreconfigsa`:**

| Secret name |
|-------------|
| `MORGAN-STANLEY-CLIENT-ID` or `SOVEREIGN-SOV-MSNYUS33-9401238847-CLIENT-ID` |
| `MORGAN-STANLEY-CLIENT-SECRET` |
| `MORGAN-STANLEY-API-KEY` |
| `MORGAN-STANLEY-OPERATOR-APPROVAL-SECRET` |
| `MSNYUS33-PORTAL-LOGIN-SOV-MSNYUS33-9401238847` |
| `MSNYUS33-TREASURY-API-SOV-MSNYUS33-9401238847` |

**Validate:**

```powershell
python tools/load_bank_credentials.py --bank morgan_stanley --self-test
```

**Internal KoreNet request (already run):** `SOV-MS-CRED-REQUEST-20260618` - evidence in `deployments/sovereign_evidence/morgan_stanley_welcome_request_20260618/`. Credential issue API endpoints returned not-ok; **bank-side issuance still required**.

### 1B Barclays (`BARCGB22`)

**Request package:** `deployments/sovereign_evidence/credential_requests_20260618/BARCGB22_BANK_CREDENTIAL_REQUEST.md`

**Treasury account:** `SOV-BARCGB22-90212744887707` / `90212744887707`  
**Portal:** `https://barclays.bank.korenet.cloud`

**Barclays must issue (PSD2 / corporate API):**

1. OAuth2 client credentials or API key pair
2. Corporate treasury API enablement (FPS, CHAPS, SWIFT GPI)
3. Webhook/callback URLs if required
4. UAT credentials before production

**Store in Key Vault:**

| Secret name |
|-------------|
| `BARCLAYS-CLIENT-ID` |
| `BARCLAYS-CLIENT-SECRET` |
| `BARCLAYS-API-KEY` |
| `api-key-barclays-korenet-vip` (KoreNet integration token) |

### 1C Standard Bank (ZAR payroll - 150 employees)

- [ ] Confirm `STANDBANK_ZAR_CORRIDOR` funding account activated and balance confirmed by bank
- [ ] Obtain real corridor ACK: `MT199-ACK-<ref>` (not `ACK-AUTO-*`)
- [ ] Set `PAYROLL_CORRIDOR_BANK_ACK` and `PAYROLL_VAULT_BALANCE_ZAR`

### 1D Citibank (USD hub / correspondent)

- [ ] Complete Citi OAuth: `CITIBANK-CLIENT-ID`, `CITIBANK-CLIENT-SECRET` in KV
- [ ] `python tools/load_bank_credentials.py --bank citibank --self-test`

---

## Phase 2 - Sovereign control gates (all payroll)

Per `docs/runbooks/emergency-payroll-sovereign-execution-handoff.md` and `docs/emergency-payroll-real-settlement.md`.

| # | Gate | Check |
|---|------|-------|
| 1 | Funding source | Activated, KYC'd, **independently confirmed** by bank |
| 2 | PNR GO-LIVE | `state == Armed`, `killSwitchArmed == false` |
| 3 | CEO + CFO quorum | `POST .../signoff/ceo-cfo-quorum` |
| 4 | Ops PROCESS_ACK | `POST .../signoff/process-ack` |
| 5 | Bank corridor ACK | Real ACK reference recorded |
| 6 | KoreChain escrow | Armed with LICK/JWT write auth |
| 7 | Roster complete | 234 employees: country, currency, net, destination account/IBAN/BIC |
| 8 | Tax rate | Confirm 50% PAYE summary vs statutory intent before SARS filing |
| 9 | No fallback flags | Do **not** set `PAYROLL_DRY_RUN`, `PAYROLL_AUTO_COMPLETE`, `PAYROLL_ALLOW_SOVEREIGN_FALLBACK` |

**Confirmation phrase (execution only):**

```
CONFIRM RUNBOOK EXECUTION: RB-EMERGENCY-PAYROLL-SOV-001
```

---

## Phase 3 - Payment routing by employee bucket

| Bucket | Count | Currency | Paying rail / bank | Connector |
|--------|-------|----------|-------------------|-----------|
| South Africa | 150 | ZAR | SA EFT / RTGS (PASA) | Standard Bank corridor |
| International USD | 53 | USD | FedWire / SWIFT `pacs.008` | Morgan Stanley or Citi (once creds live) |
| International GBP | 11 | GBP | FPS / CHAPS / SWIFT | Barclays (once creds live) |
| International EUR | 15 | EUR | SEPA / SWIFT | Barclays / correspondent |
| International CAD | 5 | CAD | SWIFT `pacs.008` | International connector |

**Per employee outputs:** Pay Pack PDF + Payslip PDF (v7.7.7), LICK-sealed evidence.

---

## Phase 4 - Preflight and execution

### Readiness (no dispatch)

```powershell
python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only
```

### Split employment packs (if re-run needed)

```powershell
python Scripts/split_employment_contracts_sa_tac.py
```

### Record corridor ACK

```powershell
python Scripts/record_corridor_bank_channel_ack.py EPR-RB-<runbook-id> `
  --ack-reference MT199-ACK-<ref> `
  --acknowledged-by "The Operator Ops"
```

### Full production run (after all gates)

```powershell
python Scripts/execute_emergency_payroll_sovereign_orchestration.py --ceo-approval --cfo-approval
```

---

## Phase 5 - Statutory remittance (ZA)

After salary wires, fund SARS remittance from TAC totals:

| Type | Amount (ZAR, summary run) |
|------|---------------------------|
| PAYE | 70,217,786.46 |
| UIF (EE+ER) | 53,136.00 |
| SDL | 1,404,355.71 |

Reference: `PRN-202606-D68A003E3BAC`  
Source: `tac-statutory-summary-2026-06.json`

---

## Phase 6 - Post-settlement evidence

- [ ] `RUNBOOK_EXECUTION_COMPLETED` audit events
- [ ] Per-payment real `bankAck` (not transport-only success)
- [ ] Payslips + pay packs in evidence pack
- [ ] SARS remittance confirmation
- [ ] SA Labour submission receipt

---

## Quick reference paths

| Item | Path |
|------|------|
| This checklist | `docs/ops/payroll-treasury-all-payments-operator-checklist-v1.md` |
| MS onboarding | `docs/bank-onboarding/morgan-stanley-onboarding.md` |
| MS activation guide | `docs/guides/morgan_stanley_full_activation_and_online_banking.md` |
| Payroll handoff | `docs/runbooks/emergency-payroll-sovereign-execution-handoff.md` |
| MS connector | `korenet_infrastructure/banking_rails/morgan_stanley_connector.py` |
| Barclays profile | `config/banks/barclays.yaml` |
| Credential loader | `tools/load_bank_credentials.py` |
| MS cred request evidence | `deployments/sovereign_evidence/morgan_stanley_welcome_request_20260618/` |
