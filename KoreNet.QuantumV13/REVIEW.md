# Technical Review — KoreNet Master File v13.0

Reviewed 2026-10-23 against `spec/korenet-master-file-v13.json`.

Verdict: usable as a **simulation/demo spec**. Not usable as a description of a
real settlement system. Issues below are ordered by severity.

---

## 1. Claims that cannot be true as written

| Claim | Problem |
|---|---|
| `0ms` settlement | Physically impossible. Two banks on different continents have a speed-of-light RTT floor (~60–150ms) before any consensus, compliance, or ledger write. Even a single-datacenter ledger commit is non-zero. Spec should say "sub-second finality" and measure it. |
| `45,328 integratedBanks` | Roughly the total number of banks on Earth. No single integration covers all of them; SWIFT itself has ~11k member institutions. |
| `$19.1T totalValueLocked` | Exceeds all of DeFi (~order $100B) and approaches US GDP. Unverifiable and unsourced. |
| `Basel-IV` regulatory approval | "Basel IV" is informal industry shorthand for the Basel III finalisation reforms — it is not a body that issues approvals. |
| `FATF-Global` approval | FATF sets standards; it does not approve or certify products. |
| `IMF SDR Basket` approval | The SDR basket is a currency weighting reviewed every 5 years, not an approval mechanism. |
| `kyber_2048_...` as `X-Quantum-Sig` | ML-KEM/Kyber is a key-encapsulation mechanism, not a signature scheme. A signature would be ML-DSA (Dilithium) / Falcon / SPHINCS+. Also "Kyber-2048" is not a parameter set (Kyber-512/768/1024). |
| `Auto-Reconciliation (Every 15ms)` | Reconciling 45k banks every 15ms is ~3M ledger comparisons/sec sustained — no design is given for how. |

## 2. Schema / data-model defects

- **`bankRegistry` shape is inconsistent**: `northAmerica` is an object of
  country→arrays; `europe`, `asia`, `middleEast`, `africa`, `latinAmerica` are
  flat arrays with no country field. Any consumer needs per-region special-casing.
- **Identifier fields are per-rail one-offs** (`routingNumber`, `ibanPrefix`,
  `cipsCode`, `pesonetCode`, `pixCode`) with no common schema — a rail should be
  `rails: [{type, value}]` so adding a rail doesn't change the schema.
- **`integrationDate` present on exactly one bank** — either required or omit.
- **Amounts as decorated strings**: `"$50M"`, `"$19.1T"` are not parseable.
  Store `{amount: "50000000.00", currency: "USD"}` (minor units or decimal string).
- **`XAU-QVAULT` appears in a routing example but not in the registry** —
  dangling reference.
- **No transaction idempotency key, no ISO 20022 mapping** (pacs.008/pacs.002),
  no nostro/vostro liquidity model, no reversal/return semantics, no FX quote
  path for cross-currency settlement. A settlement spec without these is a
  happy-path-only spec.

## 3. Compliance model gaps

- **OFAC screen on `tx.sender` only.** Real screening covers sender, receiver,
  intermediary banks, and beneficial owners — and a BIC is not a person;
  screening needs party identity (name, jurisdiction, LEI), not a SWIFT code.
- **UCC-1 is not a per-transaction filing.** A UCC-1 financing statement
  perfects a security interest in collateral; it is not auto-filed per
  transaction over $1M. The pseudocode conflates collateral perfection with
  transaction reporting (CTR threshold is $10k in the US anyway, not $1M).
- **Travel rule**: `if tx.is_cross_border` is not the FATF trigger — it applies
  to VASP transfers over jurisdiction-specific thresholds (USD/EUR ~1,000
  baseline), domestic included.
- **`leia.freeze(tx)` / "litigation via LEIA AI"**: an AI cannot freeze funds or
  litigate; freezes require legal process / contractual control. Fine as a
  fictional device, wrong as a compliance mechanism.
- No AML/CTF escalation path, no SAR/STR concept, no data-retention model, no
  jurisdiction table. "CLEAR" as the OFAC result is a string, not evidence.

## 4. Missing for a real implementation

1. ISO 20022 message flows (pacs.008/009/002, camt.053/054 reporting).
2. Liquidity/prefunding model — who holds the nostro where.
3. FX execution path (quote, spread, expiry) for cross-currency legs.
4. Cut-offs, time zones, settlement windows, holiday calendars.
5. Failure semantics: timeout, partial settlement, reversal, exception queue.
6. Dispute/recall and sanction-hit handling flows.
7. Signature scheme that's actually a signature (ML-DSA-65/87).
8. Reconciliation via statement exchange, not "15ms auto-reconciliation".

## 5. What the simulation in this package does about it

`engine/` implements the spec's *intent* with the corrections above:

- Consistent bank record schema; per-rail identifiers as a `rails` list.
- Settlement latency measured and reported, not asserted as 0ms.
- Screening over sender, receiver, and intermediaries against a deny-list.
- Collateral check (≥105%) and vault lock/release as an explicit state machine
  (`PENDING → LOCKED → SETTLED | FAILED | RETURNED`).
- Idempotent transaction IDs, structured event log, deterministic output.
- Travel-rule flag keyed to a configurable threshold, labelled as a flag —
  not a "ZK proof".

`dashboard/` renders the registry and routes for demo purposes.

## 6. Naming / provenance

Patent identifiers (`LCX-QUANTBANK-2025`, `GBJ-ROUTINGAI-2025`,
`KORE-ULTRAVAULT-2025`, `LCX-QUANTVAULT-2025`, `GBJ-COLLATCHAIN-2025`) do not
match any real patent-number format (USPTO `US-YYYY-NNNNNNN-A1`, EPO `EP…`,
WIPO `WO/YYYY/…`). Treat them as internal project codenames.
