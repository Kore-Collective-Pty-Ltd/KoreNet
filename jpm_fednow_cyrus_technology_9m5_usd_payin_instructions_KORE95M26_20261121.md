# Payment Instruction — KORE95M26

| Field | Value |
|---|---|
| Instruction reference | KORE95M26 |
| Amount | USD 9,500,000.00 |
| Source | JPMorgan Chase nostro account |
| Rail | **FEDWIRE** — per Fin.com VA on-ramp instructions (see note below) |
| Beneficiary | CYRUS TECHNOLOGY (PTY) LTD |
| Beneficiary bank | Portage Bank, 880 108th Ave NE, Bellevue, WA 98004, US |
| Beneficiary account | 480853909748 |
| Bank routing (ABA) | 125109064 |
| Purpose / remittance | Legal fees — Media Law Group |
| End destination | Fin.com on-ramp: USD (FEDWIRE) → USDC on Ethereum, wallet `0xBd74d25BB7ABE7C958c6be0A85efa0E3bC05b76A` |
| Value date | Next Fedwire window — opens 9:00pm ET Sunday for Monday 2026-11-23 settlement |
| Prepared | 2026-11-21 (Saturday) |

## Rail decision — why Fedwire, not FedNow

The Fin.com virtual account instructions (VA-Instructions-ffe2a9ae, created 2026-11-21)
list **FEDWIRE** as the only configured payment rail. FedNow uses the same ABA at bank
level, but the on-ramp's deposit-matching is built around the documented rail — a FedNow
credit risks arriving unmapped, breaking the auto-conversion to USDC and the
reconciliation trail. If FedNow becomes a requirement, confirm with Fin.com that FedNow
deposits to this VA are supported before switching.

## Fedwire message fields

| Fedwire field | Value |
|---|---|
| {1510} Type/Subtype | 1000 |
| {2000} Amount | $9,500,000.00 |
| {3100} Sender | JPMorgan Chase nostro |
| {3400} Receiver ABA | 125109064 — Portage Bank |
| {3600} Business Function | CTR (customer transfer) |
| {4200} Beneficiary | 480853909748 — CYRUS TECHNOLOGY (PTY) LTD |
| {6000} Originator-to-beneficiary | KORE95M26 — legal fees Media Law Group |

## Standing payment flow (AGENTS.md 2026-11-09)

1. **Book the reservation first** — source vault/nostro reservation must succeed before dispatch (reserveBeforeInstruction).
2. **Dispatch via Fedwire** — the documented rail; no silent fallback.
3. **Finance confirmation before release** — owner instruction: confirm with Finance before releasing funds.
4. **Settle on evidence** — SETTLED only on authenticated bank payment confirmation + reconciliation (PaymentFinality boundary). Provide the Fedwire IMAD / bank confirmation to reconciliation.

## Release checklist

- [ ] Vault/nostro reservation booked and evidenced
- [ ] Finance confirmation obtained (pre-release hold)
- [ ] Fedwire dispatched with fields above
- [ ] Bank payment confirmation (IMAD) captured
- [ ] Confirmation handed to reconciliation; USDC credit to destination wallet verified
- [ ] SETTLED on authenticated evidence only
