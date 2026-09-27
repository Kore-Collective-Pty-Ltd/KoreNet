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

### Verification

Any KoreNet operator can reproduce the canonical payload and confirm the SHA-256
above; the shadow-ledger row is append-only and cannot be altered after the fact.
