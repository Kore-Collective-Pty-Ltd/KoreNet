# Transaction Reference Card
## KORE-CITI-2026-0927-001

**For:** Head of Treasury, Citibank N.A.
**Issued:** 2026-09-27 · KoreNet Treasury Operations

Quote this reference in any correspondence — it binds the queued Fedwire
instruction to the enrollment request below.

---

### Queued Fedwire Instruction

| Field | Value |
|---|---|
| External reference | `KORE-CITI-2026-0927-001` |
| Runbook | `RB-CITI-WF-MLG-IOLTA-FEDWIRE-USD7777777-001` |
| Shadow-ledger stream / seq | `citi-supernode-inbox` / `1` |
| Shadow ID | `2f565faf-1b35-476f-b2f6-fa03e1b70c25` |
| Canonical SHA-256 | `64796d7ca32fb79edeb4284350bcc0e1b2c665b05a77741f6803fbc3e1ce5497` |
| Evidence pack SHA-256 | `5bf1c46a3fe0c6e4c3a934b3204b0634f21c73ce7c0db428422809cd377c7ca5` |
| Amount | USD 7,777,777.77 |
| Debit account | Citi treasury `1095827401` (CITIUS33) |
| Beneficiary | Media Law Group Inc IOLTA Attorney Trust Account |
| Beneficiary bank | Wells Fargo N.A. — `WFBIUS6S` · wire routing `121000248` · acct `2861998850` |
| Remittance | "ON BEHALF OF KORE COLLECTIVE PTY LTD" |
| Payment reference | "KORE COLLECTIVE LEGAL FEES AND PROPERTY" |
| Status | `PENDING_BANK_CHANNEL` — queued; **not submitted to Citi**; awaits channel enrollment or manual CitiDirect release |

### Channel Enrollment Request (same reference family)

| Field | Value |
|---|---|
| Request | `CITIUS33-ENROLLMENT-20260927` on `rail-events` → `citi-supernode` |
| Asks | Activate CitiConnect client credentials; allowlist KoreNet egress IPs; confirm account `1095827401`; enable HMAC callback channel |
| Probe evidence | `api.citi.com` reachable; OAuth attempt returned Akamai 504 ref `97.eb3b2f17.1790546456.30f64b38` — credentials arrive but are not enrolled |
| Callback channel pack | `deployments/bank-onboarding/citi-callback-enrollment-pack.md` |

### Account Enrollment Request — `CITIUS33-ACCOUNT-ENROLLMENT-20260927-v4`

**Requested by:** Bryan Maiden — Owner, KoreNet / Kore Collective (account signatory)

Complete KoreNet Citibank account set — 18 accounts, all holders/classes:

| Account | Ccy | Class | Requested enrollment |
|---|---|---|---|
| `3601012345` | USD | Kore Treasury | CitiConnect API, statements |
| `10958274` | USD | Sovereign treasury · `POOL-CITIUS33` hub · credit line | CitiConnect API, statements, credit line reporting |
| `1095827401` | USD | Treasury operational | CitiConnect API, Fedwire, ACH, book transfer, statements |
| `1095827402` | USD | Settlement | CitiConnect API, book transfer, statements |
| `1095827501` | ZAR | Corridor nostro | Statements |
| `1095827502` | EUR | Corridor nostro | Statements |
| `1095827503` | GBP | Corridor nostro | Statements |
| `50023258486` | ZAR | Citi nostro held at Investec (`IVESZAJJ`) | Statements, nostro position reporting |
| `CITI-CORR-HUB-USD-001` | USD | Correspondent hub | Statements |
| `CITI-EUR-NOSTRO-001` | EUR | Nostro | Statements |
| `CITI-POSTQ-USD-001` | USD | Posting queue | Statements |
| `CITI-SETTLE-FEDWIRE-001` | USD | Fedwire settlement | Fedwire, statements |
| `CITI-SPV-45B-USD-001` | USD | SPV — sovereign perpetual vault | Statements, position reporting |
| `CITI-SUSPENSE-USD-001` | USD | Suspense | Statements |
| `CITI-TREAS-USD-COLLATERAL` | USD | Collateral | Statements |
| `CITI-TREAS-USD-FX` | USD | FX | Statements |
| `CITI-TREAS-USD-RESERVE` | USD | Reserve | Statements |
| `CITI-VOSTRO-USD-001` | USD | Vostro | Statements |

**No NEM entity accounts exist at Citi** — repo and `public.nostro_accounts` (408 rows)
searched: NEM is Morgan Stanley (`9401238850`, `9401238801`) live and JP Morgan
KYC-pending only.

### Topology (what Citi would be enrolling into)

| Layer | Component |
|---|---|
| Edge | `edge-citibank-ny-eastus` — verified-TLS proxy to `api.korenet.cloud` |
| Inbound | `bank-node` — `POST /api/v1/banks/citius33/callback`, HMAC-SHA256 |
| Outbound | `citibank_connector` → `api.citi.com/citiconnect/v1` (OAuth2) |
| Event bus | `korenet-servicebus` → `rail-events` → `citi-supernode` subscription |
| Instruction ledger | `railsync.bank_shadow_ledger` / `citi-supernode-inbox` — append-only |
| Registry | `bankface.citibank.production.southafricanorth` — `production_enabled=false` until enrollment |

### Companion request — Morgan Stanley `MSNYUS33-ACCOUNT-ENROLLMENT-20260927`

**Requested by:** Bryan Maiden (signatory) · ref `KORE-MS-2026-0927-001`

| Account | Number | Ccy | Class | Requested enrollment |
|---|---|---|---|---|
| MS corridor | `9401238847` | USD | International corridor | Fedwire, SWIFT gpi, statements |
| **NEM corporate treasury** | `9401238850` | USD | Corporate (Nature Environmental Management and Solutions) | Fedwire, SWIFT gpi, book transfer, statements |
| NEM signature ops | `9401238801` | USD | Signature ops (`KORE-OPS-1-MS`) | Book transfer, statements |
| Bryan Wayne Maiden personal | `9401238851` | USD | Personal treasury | Statements, Fedwire |

Liquidity pool `POOL-MSNYUS33`; pairing `MORGAN-STANLEY-TREASURY-VAULT-PAIRING-001`.

**NEM at JP Morgan:** the CSRB allocation register references NEM JP Morgan
accounts (ALLOC-004/005 — KYC check required). Account numbers are not yet on
file in `config/accounts/jpmorgan.yaml`; enrollment there awaits the KYC
provision step before numbers can be listed.

### Verification

Any KoreNet operator can reproduce the canonical payload and confirm the SHA-256
above; the shadow-ledger row is append-only and cannot be altered after the fact.
