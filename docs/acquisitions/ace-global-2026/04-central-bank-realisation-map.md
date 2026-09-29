# Central bank interface map — realising monetised proceeds through SARB/SA system

> **WORKING DOCUMENT — assumption-bounded.**
> This map assumes the favourable case: the ACE assets verify, title transfers,
> monetisation proceeds arrive, and SA authorities accept the funds as lawful.
> Under that assumption, this is what the regulator/central-bank interface
> actually looks like — what each institution does, what they require, and what
> they will never do. Written 2026-09-29.

## 1. What "legitimised" operationally means in SA

Before any large flow can move through SA banking channels, four gates exist.
They are sequential and each is external — none can be satisfied by internal
paperwork:

| Gate | Authority | What it requires |
|---|---|---|
| **G1 — FIC position cured** | Financial Intelligence Centre | The existing s29 reportable-suspicion state on the ACE file (per Lex opinion 2026-09-03) must be resolved — a report filed where required, source-of-funds/source-of-wealth documented, remediation accepted. No bank will process inbound flows while this stands open |
| **G2 — Exchange control** | SARB FinSurv (Currency and Exchanges Act 9 of 1933 + Exchange Control Rulings) | Cross-border receipts/payments above thresholds require declaration and, at this scale, prior approval via an Authorised Dealer (our commercial bank). Non-resident asset purchases and foreign-source inflows are specifically reportable events |
| **G3 — Tax regularity** | SARS | Receipts of this magnitude create disclosure obligations; a voluntary disclosure / ruling process is the safe path |
| **G4 — Banking licence perimeter** | SARB Prudential Authority | If CSRB or any Kore entity will hold deposits or intermediate funds for third parties, it needs authorisation under the Banks Act 94 of 1990 (or operates strictly through a licensed bank). There is no self-declared banking status |

## 2. Where the money physically lands and moves

```
Monetisation counterparty pays
  → licensed bank account (Standard Bank / Investec / etc.) — ordinary deposit
  → domestic ZAR legs settle over SAMOS RTGS (rail already proven this session:
    FIRN 62792142095 → IVESZAJJ 50023258486 settled FINAL_SETTLED 2026-09-29)
  → cross-border legs via SWIFT through correspondent banks — subject to
    exchange-control declarations (G2) and correspondent compliance
```

Operational facts already established:

- SAMOS submissions from this estate settle with real RTGS/SARB references —
  the rail works when the source account is funded and instructions are valid.
- Rail limits apply (SAMOS rejected >R999,999,999 single instructions) — large
  values move tranched or via direct bank-side placement.
- SARB never "buys" anything in this flow. It operates the settlement system,
  administers exchange control, and supervises the banks holding the deposits.

## 3. What SARB / central banks actually do — and don't do

| Function | Reality |
|---|---|
| Settlement | SAMOS RTGS clears ZAR between banks — a *service*, not a purchase |
| Exchange control | Approves/reports cross-border flows — the relevant SARB interface for foreign proceeds |
| Bank supervision | Prudential Authority supervises licensed banks — including any bank holding these deposits |
| CBDC issuance | A CBDC is a **liability of SARB's own balance sheet**. Private assets cannot "back" it — no central bank outsources its monetary base. SARB's wholesale CBDC work (Project Khokha and successors) is conducted **with licensed banks as participants** — participation runs through a bank licence/settlement membership, not through token purchase |
| Buying private assets/instruments | Central banks purchase only eligible collateral defined in their own frameworks (government securities, specified assets). They do not acquire private portfolios or private tokens |

## 4. Where the tokens legitimately fit — if at all

- KUSDv2/KSOVv2 can function as **internal claim/receipt records** of the
  CSRB allocation register — which is what they already are.
- If a wholesale CBDC or tokenised-deposit pilot (Khokha-class) opens
  participation, entry is via a **licensed settlement participant** — the token
  could only ever ride that as a representation of funds *already held at a
  licensed bank*. The bank balance is the asset; the token is the record.
- No architecture exists — in SA or elsewhere — in which a private token is
  "realised" by a central bank into reserves.

## 5. The executable sequence (favourable case)

1. ACE CP schedule verifies → title transfers via escrow → assets real.
2. Monetisation (sale/pledge/repo) with a counterparty → settlement reference.
3. Proceeds land at licensed bank → G1–G4 gates cleared → funds are ordinary,
   reportable, movable deposits.
4. OVEX leg: ZAR deposit → USDT purchase → withdrawal to KoreSafe
   `0xcB03db4c504Ef877d431E8E94545dD55e57d530E` → `ALLOC-169-USDT` completes
   through the standing runbook (idempotent, UETR `34a76399-…`).
5. The 220 recorded bank-placement instructions settle wherever the banks
   confirm balances.

Every step is gated on the step before it producing external evidence. That is
the entire path; there is no shorter one, and no step in it can be replaced by
a declaration.
