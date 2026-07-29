<<<<<<< HEAD
# KoreID Interpretation Guide

> **Status:** Canonical reference (ratified 2026-07-08). Single source of truth for
> reading every character of a KoreID. Pairs with `config/koreid/koreid_registry_tables.sql`
> and the generator `symbolic/core/koreid_display_service.py`.
>
> **No fabricated values.** Currency codes are ISO-4217 numeric → hex (deterministic);
> network / treasury / operation codes are platform-registry assignments. Codes are
> **append-only** — never reassigned.

---

## 1. Two tiers

A KoreID is two-tier. The **display number** is a compact, human-readable, lineage-
encoding key; the **secondary record** carries everything that does not fit the fixed
widths, joined by the full GUID (`kore_guid_registry: display_id → full_guid`).

| Tier | Form | Purpose | Constraint |
|---|---|---|---|
| **1 — Display number** | 45-char `DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX` | lineage + bridging + at-a-glance routing | fixed hex widths |
| **2 — Secondary record** | row keyed by `full_guid` | rich semantics, full identity, audit | uncapped |

---

## 2. Display-number character map (Tier 1)

```
 DDMMYY TT / PP T NNNNN - CCC K - AAAA - BBBB - PPPP T CCCC RRR
 └S1(8)─┘    └───S2(8)──┘  └S3┘   S4     S5    └────S6(12)─────┘
```

| Segment | Field | Width | Meaning | Lookup table |
|---|---|---|---|---|
| S1 | `DDMMYY` | 6 dec | UTC issue date | — |
| S1 | `TT` (CT) | 2 hex | **current** id-type (record kind) | `kore_id_type` |
| S2 | `PP` (PT) | 2 hex | **parent** id-type | `kore_id_type` |
| S2 | `T` | 1 hex | **parent** treasury family | `kore_treasury` |
| S2 | `NNNNN` | 5 hex | **parent / originating network** | `kore_network` |
| S3 | `CCC` | 3 hex | currency (ISO-4217 numeric → hex) | `kore_currency` |
| S3 | `K` | 1 hex | XOR checksum (tamper-evident) | computed |
| S4+S5 | current net | 8 hex | **current network** (where value sits now) | `kore_network_current` |
| S6 | `PPPP` | 4 hex | parent monthly sequence | — |
| S6 | `T` | 1 hex | **current** treasury family | `kore_treasury` |
| S6 | `CCCC` | 4 hex | current monthly sequence | — |
| S6 | `RRR` | 3 hex | nonce | — |

**Lineage / bridging:** S2 gives the **originating chain** and S4+S5 the **current
chain** — so `origin → current` is recoverable straight from the id. That is what makes
bridging value out easy: the id itself names both the source and destination network.

---

## 3. Tier-1 lookup values

### 3.1 `kore_currency` (3-hex = ISO-4217 numeric → hex)
| Sym | ISO# | hex | | Sym | ISO# | hex |
|---|---|---|---|---|---|---|
| USD | 840 | `348` | | JPY | 392 | `188` |
| GBP | 826 | `33a` | | SGD | 702 | `2be` |
| EUR | 978 | `3d2` | | ZAR | 710 | `2c6` |
| CHF | 756 | `2f4` | | AED | 784 | `310` |
| **BTC** | *901\** | `385` | | **USDT** | *902\** | `386` |
| **USDC** | *903\** | `387` | | | | |

\* Crypto has no ISO-4217 code → **private range 900–999** (never collides with a real fiat code).

### 3.2 `kore_treasury` (1-hex FAMILY — coarse routing only; full identity in Tier 2)
| code | family |
|---|---|
| `0` | Default |
| `1` | Primary |
| `2` | Secondary |
| `3` | Reserve |
| `4` | **Vector Zulu** |
| `5` | **KoreNet Sovereign** |

### 3.3 `kore_network` (5-hex PARENT / origin — KoreNet compact enum)
| code | network |
|---|---|
| `40001` | KoreNet / **KoreChain** |
| `40002` | TestNet |
| `40003` | DevNet |
| `40010` | **Ethereum** |
| `40011` | **Tron** |
| `40012` | **Amitis** |
| `40013` | **SWIFT** (fiat-origin marker) |
| `40014` | **Bitcoin** |

### 3.4 `kore_network_current` (8-hex CURRENT — real chain id where numeric, else KoreNet-assigned)
| code | network | note |
|---|---|---|
| `0a1b03e8` | KoreChain Mainnet | KoreNet |
| `0a1b03e9` | KoreNet TestNet | KoreNet |
| `0a1b03ea` | KoreNet DevNet | KoreNet |
| `00000001` | Ethereum Mainnet | **EVM chain id 1** |
| `2b6653dc` | Tron Mainnet | **chain id 728126428** |
| `00000038` | BNB Smart Chain | EVM chain id 56 |
| `00000089` | Polygon PoS | EVM chain id 137 |
| `0a1b0401` | Amitis | KoreNet-assigned |
| `0a1b0402` | SWIFT Rail | KoreNet-assigned (fiat rail) |
| `0a1b0403` | Bitcoin Mainnet | KoreNet-assigned (UTXO) |

---

## 4. Tier-2 (secondary) lookups

### 4.1 `kore_operation_type` (2-hex, reserved range `0x20`–`0x2f`)
| code | operation | | code | operation |
|---|---|---|---|---|
| `20` | DEPOSIT | | `25` | REDEEM |
| `21` | WITHDRAWAL | | `26` | BURN_SELL |
| `22` | PAYMENT | | `27` | CLOSE |
| `23` | MINT | | `28` | ANCHOR_CONFIRM |
| `24` | SETTLE | | | |

Operations live in Tier 2 (uncapped) but carry a 2-hex code so they can be embedded
in an operation-KoreID's display id-type when needed — without colliding with the
entity id-types (`0x00`–`0x0c`).

### 4.2 Other Tier-2 tables
- `kore_message_type` — ISO 20022 / SWIFT MT (pacs.008, pacs.009, MT103, camt.053, …).
- `kore_network_full` — full chain descriptor (real chain id, family EVM/UTXO/FIAT_RAIL/KORECHAIN, finality, native asset).
- `kore_asset_full` — token contract / mint address behind a currency hex.
- `kore_treasury_full` — full treasury identity (VZ, KoreNet Sovereign, CSRB, UAK, Royal Dragon Vaults …) mapped to a 1-hex family.
- `kore_id_extended` — the record keyed by `full_guid` tying it all together.

---

## 5. BIC directory → KoreID (`kore_bic_koreid`)

A companion table maps each BIC to the KoreID segment codes to use for that
counterparty, so a correct KoreID is assembled straight from the bank row:

| bic | parent net | current net | ccy | meaning |
|---|---|---|---|---|
| `SBZAZAJJ` | `40013` (SWIFT) | `0a1b0402` (SWIFT rail) | `2c6` (ZAR) | Standard Bank SA, ZAR via SWIFT |
| `CSRBKORE` | `40001` (KoreChain) | `0a1b03e8` | `348` (USD) | CSRB, USD on KoreChain |

---

## 6. Worked example (VZ mirror-mint of a USD payment, ETH→KoreChain)

`070826 22 / 22 5 40010 - 348 X - 0000 - 0001 - 0001 5 0002 abc`

- **date** `070826` (08 Jul 2026), **CT** `22` = PAYMENT-class record
- **parent** id-type `22` PAYMENT, parent treasury `5` KoreNet Sovereign, **parent net `40010` = Ethereum (origin)**
- currency `348` = **USD**, checksum `X`
- **current net `00000001` = Ethereum Mainnet** (before bridge) — after the mirror mint settles on KoreChain the child id's current net becomes `0a1b03e8`
- current treasury `5`, sequences + nonce in S6

The **secondary record** (`full_guid`) then carries `current_operation=23 (MINT)`,
`message_type=pacs.008`, the counterparty KoreID, the USDT/USDC `asset_code`, and the
sanctions ref — none of which needs to bloat the display number.
=======
# KoreID Interpretation Guide

> **Status:** Canonical reference (ratified 2026-07-08). Single source of truth for
> reading every character of a KoreID. Pairs with `config/koreid/koreid_registry_tables.sql`
> and the generator `symbolic/core/koreid_display_service.py`.
>
> **No fabricated values.** Currency codes are ISO-4217 numeric → hex (deterministic);
> network / treasury / operation codes are platform-registry assignments. Codes are
> **append-only** — never reassigned.

---

## 1. Two tiers

A KoreID is two-tier. The **display number** is a compact, human-readable, lineage-
encoding key; the **secondary record** carries everything that does not fit the fixed
widths, joined by the full GUID (`kore_guid_registry: display_id → full_guid`).

| Tier | Form | Purpose | Constraint |
|---|---|---|---|
| **1 — Display number** | 45-char `DDMMYYTT/XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX` | lineage + bridging + at-a-glance routing | fixed hex widths |
| **2 — Secondary record** | row keyed by `full_guid` | rich semantics, full identity, audit | uncapped |

---

## 2. Display-number character map (Tier 1)

```
 DDMMYY TT / PP T NNNNN - CCC K - AAAA - BBBB - PPPP T CCCC RRR
 └S1(8)─┘    └───S2(8)──┘  └S3┘   S4     S5    └────S6(12)─────┘
```

| Segment | Field | Width | Meaning | Lookup table |
|---|---|---|---|---|
| S1 | `DDMMYY` | 6 dec | UTC issue date | — |
| S1 | `TT` (CT) | 2 hex | **current** id-type (record kind) | `kore_id_type` |
| S2 | `PP` (PT) | 2 hex | **parent** id-type | `kore_id_type` |
| S2 | `T` | 1 hex | **parent** treasury family | `kore_treasury` |
| S2 | `NNNNN` | 5 hex | **parent / originating network** | `kore_network` |
| S3 | `CCC` | 3 hex | currency (ISO-4217 numeric → hex) | `kore_currency` |
| S3 | `K` | 1 hex | XOR checksum (tamper-evident) | computed |
| S4+S5 | current net | 8 hex | **current network** (where value sits now) | `kore_network_current` |
| S6 | `PPPP` | 4 hex | parent monthly sequence | — |
| S6 | `T` | 1 hex | **current** treasury family | `kore_treasury` |
| S6 | `CCCC` | 4 hex | current monthly sequence | — |
| S6 | `RRR` | 3 hex | nonce | — |

**Lineage / bridging:** S2 gives the **originating chain** and S4+S5 the **current
chain** — so `origin → current` is recoverable straight from the id. That is what makes
bridging value out easy: the id itself names both the source and destination network.

---

## 3. Tier-1 lookup values

### 3.1 `kore_currency` (3-hex = ISO-4217 numeric → hex)
| Sym | ISO# | hex | | Sym | ISO# | hex |
|---|---|---|---|---|---|---|
| USD | 840 | `348` | | JPY | 392 | `188` |
| GBP | 826 | `33a` | | SGD | 702 | `2be` |
| EUR | 978 | `3d2` | | ZAR | 710 | `2c6` |
| CHF | 756 | `2f4` | | AED | 784 | `310` |
| **BTC** | *901\** | `385` | | **USDT** | *902\** | `386` |
| **USDC** | *903\** | `387` | | | | |

\* Crypto has no ISO-4217 code → **private range 900–999** (never collides with a real fiat code).

### 3.2 `kore_treasury` (1-hex FAMILY — coarse routing only; full identity in Tier 2)
| code | family |
|---|---|
| `0` | Default |
| `1` | Primary |
| `2` | Secondary |
| `3` | Reserve |
| `4` | **Vector Zulu** |
| `5` | **KoreNet Sovereign** |

### 3.3 `kore_network` (5-hex PARENT / origin — KoreNet compact enum)
| code | network |
|---|---|
| `40001` | KoreNet / **KoreChain** |
| `40002` | TestNet |
| `40003` | DevNet |
| `40010` | **Ethereum** |
| `40011` | **Tron** |
| `40012` | **Amitis** |
| `40013` | **SWIFT** (fiat-origin marker) |
| `40014` | **Bitcoin** |

### 3.4 `kore_network_current` (8-hex CURRENT — real chain id where numeric, else KoreNet-assigned)
| code | network | note |
|---|---|---|
| `0a1b03e8` | KoreChain Mainnet | KoreNet |
| `0a1b03e9` | KoreNet TestNet | KoreNet |
| `0a1b03ea` | KoreNet DevNet | KoreNet |
| `00000001` | Ethereum Mainnet | **EVM chain id 1** |
| `2b6653dc` | Tron Mainnet | **chain id 728126428** |
| `00000038` | BNB Smart Chain | EVM chain id 56 |
| `00000089` | Polygon PoS | EVM chain id 137 |
| `0a1b0401` | Amitis | KoreNet-assigned |
| `0a1b0402` | SWIFT Rail | KoreNet-assigned (fiat rail) |
| `0a1b0403` | Bitcoin Mainnet | KoreNet-assigned (UTXO) |

---

## 4. Tier-2 (secondary) lookups

### 4.1 `kore_operation_type` (2-hex, reserved range `0x20`–`0x2f`)
| code | operation | | code | operation |
|---|---|---|---|---|
| `20` | DEPOSIT | | `25` | REDEEM |
| `21` | WITHDRAWAL | | `26` | BURN_SELL |
| `22` | PAYMENT | | `27` | CLOSE |
| `23` | MINT | | `28` | ANCHOR_CONFIRM |
| `24` | SETTLE | | | |

Operations live in Tier 2 (uncapped) but carry a 2-hex code so they can be embedded
in an operation-KoreID's display id-type when needed — without colliding with the
entity id-types (`0x00`–`0x0c`).

### 4.2 Other Tier-2 tables
- `kore_message_type` — ISO 20022 / SWIFT MT (pacs.008, pacs.009, MT103, camt.053, …).
- `kore_network_full` — full chain descriptor (real chain id, family EVM/UTXO/FIAT_RAIL/KORECHAIN, finality, native asset).
- `kore_asset_full` — token contract / mint address behind a currency hex.
- `kore_treasury_full` — full treasury identity (VZ, KoreNet Sovereign, CSRB, UAK, Royal Dragon Vaults …) mapped to a 1-hex family.
- `kore_id_extended` — the record keyed by `full_guid` tying it all together.

---

## 5. BIC directory → KoreID (`kore_bic_koreid`)

A companion table maps each BIC to the KoreID segment codes to use for that
counterparty, so a correct KoreID is assembled straight from the bank row:

| bic | parent net | current net | ccy | meaning |
|---|---|---|---|---|
| `SBZAZAJJ` | `40013` (SWIFT) | `0a1b0402` (SWIFT rail) | `2c6` (ZAR) | Standard Bank SA, ZAR via SWIFT |
| `CSRBKORE` | `40001` (KoreChain) | `0a1b03e8` | `348` (USD) | CSRB, USD on KoreChain |

---

## 6. Worked example (VZ mirror-mint of a USD payment, ETH→KoreChain)

`070826 22 / 22 5 40010 - 348 X - 0000 - 0001 - 0001 5 0002 abc`

- **date** `070826` (08 Jul 2026), **CT** `22` = PAYMENT-class record
- **parent** id-type `22` PAYMENT, parent treasury `5` KoreNet Sovereign, **parent net `40010` = Ethereum (origin)**
- currency `348` = **USD**, checksum `X`
- **current net `00000001` = Ethereum Mainnet** (before bridge) — after the mirror mint settles on KoreChain the child id's current net becomes `0a1b03e8`
- current treasury `5`, sequences + nonce in S6

The **secondary record** (`full_guid`) then carries `current_operation=23 (MINT)`,
`message_type=pacs.008`, the counterparty KoreID, the USDT/USDC `asset_code`, and the
sanctions ref — none of which needs to bloat the display number.
>>>>>>> origin/main
