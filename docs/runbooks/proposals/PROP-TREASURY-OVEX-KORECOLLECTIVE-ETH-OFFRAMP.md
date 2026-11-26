# Treasury Proposal Spec — OVEX / Kore Collective ETH Off-Ramp Beneficiary

> **Status:** DRAFT — for Treasury + Compliance review and registration.
> **This document contains NO execution logic and authorizes NOTHING.**
> It is a request for the Treasury and Compliance functions to independently
> verify a beneficiary and, if approved, register a destination allow-list
> amendment to an existing gated runbook. Nothing in this file moves value.

---

## 1. Summary

| Field | Value |
|---|---|
| Proposal ID | `PROP-TREASURY-OVEX-KORECOLLECTIVE-ETH-OFFRAMP` |
| Requested by | _(operator name — must NOT be the sole approver)_ |
| Date raised | 2026-07-02 |
| Target runbook | `RB-ETH-PRODUCTION-WITHDRAWAL-20260612` |
| Change type | Destination allow-list amendment (add 1 beneficiary) |
| Asset / path | KUSD → USDC → ETH (existing runbook path; unchanged) |
| Requested amount | ~30 ETH _(exact amount to be fixed at authorization time)_ |
| Final destination | Kore Collective corporate account at OVEX (SA-regulated VASP) |

---

## 2. Why this is a proposal, not a change

The existing runbook
[RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py](../../../runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py)
hard-restricts withdrawals to a two-address treasury allow-list
([`WHITELISTED`, line ~31](../../../runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py#L31)).
Sending to any other destination — including an exchange deposit address —
is **rejected by design**.

Adding a beneficiary is a controlled treasury governance action. It must be
approved and registered by Treasury + Compliance under segregation of duties,
**not** edited ad hoc by the requesting operator. This spec is the input to
that review.

---

## 3. Beneficiary verification checklist (Compliance-owned)

All items MUST be completed and evidenced by Compliance before any allow-list
amendment is registered. The requesting operator cannot self-attest these.

- [ ] **Legal entity confirmed** — "Kore Collective" registered name, jurisdiction, registration number.
- [ ] **Account ownership at OVEX** — documentary proof the OVEX account is owned/controlled by the confirmed entity (not an individual).
- [ ] **Beneficial ownership (UBO)** — UBO register, 25% threshold, PEP screening.
- [ ] **VASP due diligence on OVEX** — licensing/FSP status (SA FSCA), AML program adequacy.
- [ ] **Sanctions screening** — entity, UBOs, and the deposit address against OFAC/SDN + SA sanctions lists (50% rule applied).
- [ ] **Travel Rule** — originator/beneficiary VASP data exchange satisfied for the transfer size.
- [ ] **Source of funds** — documented basis for the KUSD being off-ramped.
- [ ] **Business purpose** — written rationale for the disbursement to a corporate exchange account.
- [ ] **Deposit address integrity** — OVEX-issued ETH deposit address for the Kore Collective account, network = Ethereum mainnet, confirmed via a control test (small verified deposit) before full amount.

### Fields to be supplied and verified (do NOT pre-fill from this doc)

| Field | To be provided by | Verified by |
|---|---|---|
| Entity legal name + reg. no. | Requesting operator | Compliance |
| OVEX account reference | Requesting operator | Compliance |
| OVEX ETH deposit address (`0x…`) | OVEX / account holder | Compliance (control-test) |
| Exact ETH amount | Treasury | Treasury |
| Beneficiary VASP travel-rule endpoint | Compliance | Compliance |

---

## 4. Segregation of duties (Treasury-owned)

*(All four items are `mandatory: separation of duties — treasury allow-list
amendments for value transfer; role: two independent authorized treasury
signers + compliance; resume automation: never.)*

- [ ] **Initiator ≠ approver** — the operator raising this proposal is not one of the two required approvers.
- [ ] **Dual control** — two independent authorized treasury signers approve the amendment.
- [ ] **Beneficiary ≠ any KoreNet operator personal account** — explicit attestation this is a corporate account, not a pass-through to an individual.
- [ ] **No layering** — this is a direct disbursement to the verified beneficiary, not a treasury→treasury→external chain used to obscure destination.

---

## 5. Execution controls that remain mandatory (unchanged)

If and only if sections 3 and 4 are fully satisfied and the amendment is
registered, execution still flows only through the existing gated controls in
`RB-ETH-PRODUCTION-WITHDRAWAL-20260612`:

1. **PNR preflight** — must be `Armed`, kill-switch not armed
   ([status check, line ~262](../../../runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py#L262)).
2. **Destination allow-list** — beneficiary present in the registered allow-list
   ([`WHITELISTED`, line ~31](../../../runbooks/RB-ETH-PRODUCTION-WITHDRAWAL-20260612.py#L31)).
3. **Confirmation phrase** — `CONFIRM RUNBOOK EXECUTION: RB-ETH-PRODUCTION-WITHDRAWAL-20260612`
   from an authorized operator.
4. **Real on-chain tx-hash validation** — synthetic refs rejected.
5. **LICK-signed audit event** + Teams notification on completion.

> The allow-list amendment itself is applied by Treasury governance in the
> registered runbook definition — **not** by editing the file as part of this
> proposal.

---

## 6. Amount discipline

- ETH amount is fixed **exactly** at authorization time by Treasury (no "around 30").
- KUSD sizing uses the runbook's existing `eth_usd_rate` / `bridge_slippage_pct`
  parameters; exact-decimal, no silent rounding.
- A **control test** (small verified deposit) to the OVEX address MUST precede
  the full-value transfer. *(mandatory: irreversible on-chain destination
  verification — a wrong address cannot be recalled; role: treasury operator;
  resume automation: never — the test deposit IS the verification.)*

---

## 7. Sign-off block (to be completed on registration)

| Role | Name | Decision | Date | Evidence ref |
|---|---|---|---|---|
| Compliance (KYC/AML/sanctions) | | ☐ Approve ☐ Reject | | |
| Treasury approver 1 | | ☐ Approve ☐ Reject | | |
| Treasury approver 2 | | ☐ Approve ☐ Reject | | |
| Sovereign signer (LICK) | | ☐ Approve ☐ Reject | | |

---

## 8. Error routing

Any rejection or control failure during review or execution publishes to
`korenet-compliance-errors` (compliance gate) or `korenet-payment-errors`
(execution gate) with `correlationId`, `severity`, and the failing check.
