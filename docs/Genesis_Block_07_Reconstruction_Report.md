# Genesis Block 07 — Forensic Reconstruction Report

**Date:** 2026-09-13
**Branch:** `fix/bank-mcp-router-registration` @ `8305ed6ce4`
**Scope:** §34 A–F of the Continental Bridge / Arena / Genesis Block 07 brief
**Status:** Genesis activation path **STOPPED** under §35

> **Evidence discipline.** Every claim below is either (a) verified directly against
> the working tree on 2026-09-13, or (b) explicitly attributed to the prior genesis
> truthfulness audit of 2026-09-03 and marked `[2026-09-03 audit]`. Nothing here is
> inferred. Values that cannot be derived from authoritative inputs are marked
> `UNRESOLVED` rather than estimated.

---

## A. Repository findings

### A.1 Two independent Block 07 implementations exist

There is no single authoritative Block 07. Two unrelated implementations coexist:

| # | Implementation | Language | Tracked | Produces |
|---|---|---|---|---|
| 1 | `GenesisBlock07.Module` | C# / .NET 10 | yes | gRPC service, KoreChain anchor |
| 2 | `korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py` | Python | yes | on-chain attestations + M1 burn |

They share no data model, no hash function and no state. Implementation 1 is the
service that answers `GetGenesisState` in the cluster; implementation 2 is what
actually writes to chain. This is the §35 "two systems claim to be authoritative"
condition.

### A.2 Continental Bridge and Arena do not exist

Repo-wide regex searches return **zero matches**:

- `Continental ?Bridge|ContinentalBridge` → 0
- `KoreArena|Kore Arena|ArenaExecution` → 0

Neither is a brownfield reconciliation target. Building §§6–11 would require
inventing corridors, participants, liquidity and settlement records — prohibited by
§6 and §2.

### A.3 Genesis has never executed  `[2026-09-03 audit]`

- `genesis_core.genesis_runs` = **0 rows**; all `genesis_*` schemas migrated but empty.
- `korenet-ledgertruth:77.7.7` is a **stub image** — `GET /openapi.json` returns
  39 bytes and exposes no genesis routes, so `POST /api/genesis/execute` has nowhere
  to land.

Consequence: there is no sealed production evidence pack anywhere to reconstruct from.

---

## B. Existing Block 07 implementation findings

All references: [GenesisBlock07.Module/Services/GenesisBlock07Service.cs](GenesisBlock07.Module/Services/GenesisBlock07Service.cs)

### B.1 The commitment is non-reproducible by construction

```csharp
var data = $"GB07:{epochId}:{request.BlockId}:...:{DateTime.UtcNow.Ticks}";
```

`ComputeGenesisBlockHash` ([L548](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L548))
appends `DateTime.UtcNow.Ticks`. `GenerateEpochId`
([L538](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L538)) uses `UtcNow`
plus `Guid.NewGuid()`. Identical inputs therefore produce a **different hash on every
invocation**, and `Ticks` is never persisted — so the commitment can never be
recomputed by anyone, including the system that produced it. `ComputeFinalityProof`
carries the same defect.

This directly violates §3: canonical serialization must not depend on runtime
timestamps or random identifiers.

### B.2 The read path fabricates, using a different hash function

`GetGenesisStateAsync` ([L181](GenesisBlock07.Module/Services/GenesisBlock07Service.cs#L181))
returns `ComputeHash($"genesis-{epochId}")` — **not** the value produced by
`ComputeGenesisBlockHash`. The live response field `genesis_block_hash:
c26d965c…d19ea4` `[2026-09-03 audit]` is therefore simply
`SHA256("genesis-" + epochId)`. It is not the genesis block hash and has never been.

The same method also hardcodes `"ACTIVE"`, `0` signatures collected, an empty
signatory collection and empty metadata, regardless of actual state.

### B.3 Nothing is persisted

No `DbContext`, repository or migration exists in any `.cs` file in the module.
`EntityFrameworkCore` and `Npgsql` appear only as transitive entries in
`packages.lock.json` via `Common.Fabric`. This absence is the direct cause of B.2:
the read path fabricates because there is no stored state to read.

### B.4 No verification operation exists

[genesisblock07.proto](GenesisBlock07.Module/Protos/genesisblock07.proto) declares
eight RPCs. A case-insensitive search for `verify` returns **zero matches**. The
§5 `VERIFY_GENESIS_BLOCK_07` capability has no implementation.

### B.5 The commitment covers no financial state

The hashed tuple is `blockId + commander + operator + treasurer + network` plus
entropy. It contains no state root, no monetary-state commitment, no settlement
commitment, no participant commitment and no previous-block reference.

### B.6 Documentation contradicts the code

[docs/Genesis_Block_07_Architecture.md](docs/Genesis_Block_07_Architecture.md)
documents operations `InitializeGenesisBlock`, `CreateSignatoryChain`,
`AnchorDayZero`, `ValidateSignatoryChain` and `RotateSignatoryKey`. **None of these
exist** in the proto. Conversely `SealGenesisEpoch`, `AuthorizeOperation`,
`GetLedgerAnchor` and `InitializeMoneySupplyLayer` exist but are undocumented. The
same document asserts the modules carry "zero stubs, mocks, or simulations", which
B.2 contradicts.

---

## C. Why the previous Block 07 was "verified" yet incorrect

The previous verification could not have failed, because it never recomputed
anything. The failure is structural, not a coding slip:

1. The creating hash is unreproducible (B.1), so no recomputation is possible.
2. The reading hash is a different function (B.2), so what is displayed was never
   the commitment.
3. Nothing is stored (B.3), so there is no record to compare against.
4. No verifier exists (B.4), so "verified" could only ever mean a stored string was
   compared to itself — a closed, self-certifying loop.

This is the same closed-loop pattern the 2026-09-03 audit found in
`S13/S14/S15` + `V02/V03`, where executors wrote `true` literals that the verifiers
then read back as proof.

---

## D. Canonical Block 07 definition

Implemented in [korenet_infrastructure/genesis/block07_canonical.py](korenet_infrastructure/genesis/block07_canonical.py)
(530 lines). **Untracked — created in this session, not yet committed or reviewed.**

The module is standalone and side-effect free: no network, database, signing or
mutation. Its stated scope boundary is that the orchestrator *produces* the anchor
and evidence pack, and this module *consumes* it and answers independently whether
that constitutes a valid Block 07.

**Canonical subset.** `build_canonical_block07` projects the evidence pack onto only
values that are on-chain or cryptographically derived from on-chain data:
protocol version, chain id, deployer address, and three legs — SARB attestation,
Investec attestation, M1 burn — each carrying transaction hash, block number, block
hash, receipt status and an attestation digest. All presentation, timing and
operator metadata is excluded, satisfying §3 and §17.

**Determinism rules.** Mapping keys are sorted so insertion order cannot influence
the digest; sequence order is preserved as semantic; `float` is **rejected outright**
(`CanonicalizationError`) because IEEE-754 formatting is platform-sensitive;
`Decimal` is normalised to exponent-free text; bytes are hex-encoded; JSON is emitted
with `sort_keys=True`, no whitespace, and `allow_nan=False`.

**Unresolved is not a pass.** `CheckStatus` is a three-valued enum
(`PASS` / `FAIL` / `UNRESOLVED`). `verify_block07` sets `canonical = True` only when
every check passes; absent evidence yields `UNRESOLVED` and never silently passes.
This is the §2 anti-fabrication rule made executable.

**Checks implemented** (`B07-01` … `B07-09`): structural completeness, protocol
version, canonical serializability, commitment match, SARB and Investec attestation
↔ on-chain calldata binding, and on-chain receipt success for all three legs.

---

## E. Canonical commitment

```
commitment = SHA256( b"korenet.genesis.block07.commitment.v1\x00"
                     || canonical_json(build_canonical_block07(evidence)) )
```

Domain separation ensures a Block 07 commitment can never collide with any other
SHA-256 digest produced elsewhere in the platform.

### E.1 Production commitment — `UNRESOLVED`

No production commitment is stated in this report. Per A.3, no sealed evidence pack
exists (`genesis_runs` = 0 rows), so no authoritative Block 07 commitment can be
computed. Publishing one would be fabrication.

### E.2 Synthetic verification vector

The value below was produced from **synthetic test input** to demonstrate the
algorithm. It is **not** a genesis commitment and carries no financial meaning:

```
e1ad7a482d828cd45a3cf05cf328a1f69ce1af22868a69a64d29615e71575cb4
```

---

## F. Verification evidence

Executed 2026-09-13 against the working tree:

| Property | Method | Result |
|---|---|---|
| Deterministic | commitment computed twice over same input | identical |
| Key-order independent | top-level keys reversed, recomputed | identical |
| Tamper-evident | `sarb.block_number` 7 → 8 | commitment changed |
| Float rejected | `canonical_json({'amount': 1.1})` | `CanonicalizationError` |
| Embed-safe | commitment written back into payload, recomputed | identical |

The last row matters: the orchestrator performs
`payload["canonical_commitment"] = compute_commitment(payload)`. Because
`build_canonical_block07` reads a fixed key set that excludes
`canonical_commitment`, this is **not** self-referential and is stable — verified
empirically, not assumed.

> **Fragility to watch.** That safety is a consequence of the projection's fixed key
> list. If `build_canonical_block07` were ever changed to pass through unknown keys,
> the embed would become self-referential and the commitment unstable. A regression
> test must pin this.

### F.1 Orchestrator changes (uncommitted, untested)

`block07_sovereign_genesis_orchestrator.py` (+153 / −20) adds fail-closed guards,
all raising `Block07GenesisError` rather than defaulting:

- `_resolve_burn_config` — burn amount from explicit config; rejects non-positive and ambiguous configuration
- `_get_token_decimals` — reads decimals from the contract instead of assuming 18
- `_require_success` — asserts on-chain receipt status
- `_require_anchor_window` — asserts block number within the sovereign anchor window \[7, 14]
- attaches `canonical_commitment` to the sealed payload

These changes are **unreviewed and covered by no test**.

---

## V. Remaining blockers

| # | Blocker | Effect |
|---|---|---|
| V1 | No sealed evidence pack exists (`genesis_runs` = 0) | Production commitment is `UNRESOLVED` |
| V2 | `korenet-ledgertruth` is a stub image | Genesis cannot execute at all |
| V3 | Two competing implementations (A.1) | No single authoritative Block 07 |
| V4 | Signing key / certificate reference for the genesis signer not established | §5 signature and trust-chain checks cannot be implemented |
| V5 | Intended previous-block reference undefined | §3 chain linkage cannot be validated |

---

## W. Explicitly NOT implemented

Stated plainly to avoid any false impression of completion:

- **§27 acceptance test — NOT WRITTEN.** This is the single most important missing
  deliverable: the definitive protection against another "verified but incorrect"
  Block 07. The only existing `*block07*` test is `tests/test_genesis_block07_anchor_ack.py`,
  which covers the .NET anchor-acknowledgement fix (PR #7028), not canonicalization.
- **§6–9 Continental Bridge** — not implemented; does not exist in the repository.
- **§10–11 Arena** — not implemented; does not exist in the repository.
- **The .NET `GenesisBlock07.Module` is untouched.** Every defect in section B is
  still live in the deployed service.
- **No persistence or migration** for canonical Block 07 (§18).
- **No `VerifyGenesisBlock` API or RPC** exposed (§19); verification exists only as
  an importable Python function.
- **No genesis drift detector** (§28).
- **No signature generation or certificate-chain validation** (§5) — checks B07-01…09
  cover structure, canonicalization, calldata binding and receipt status only.
- **Nothing deployed** (§31); no SharePoint publication (§30).
- **`block07_canonical.py` is untracked** — not committed, not reviewed, not in CI.

---

## Conclusion

The canonical *mechanism* now exists and is empirically deterministic,
tamper-evident and independently checkable. The canonical *value* does not, and
cannot be produced until V1 and V2 are resolved.

Under §35, the genesis activation path remains **STOPPED**. The system cannot yet
answer *"why is this the canonical Genesis Block 07?"* — because no authoritative
Block 07 has ever been sealed.
