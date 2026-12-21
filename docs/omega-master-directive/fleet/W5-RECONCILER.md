# W5-RECONCILER — Simulated/Placeholder Chain-Hash Reconciliation

**Scope:** locate and reconcile tx-hashes persisted into KorePaymentMirror
tranche stores by the pre-fix `KorePaymentMirrorChainClient` fallback
(`W3-FORCE-GAP.md` §8, commit `a6578f7d37`). Deliverable is a **report +
dry-run-first tool** — no source data files were modified, no git commit made,
and live cleanup requires explicit owner approval.

**Tool:** `Scripts/reconcile_simulated_placeholder_hashes.py`
**Machine report:** `docs/omega-master-directive/fleet/W5-RECONCILER.json`

---

## 1. Where the placeholder hashes live

### 1.1 Authoritative store — PostgreSQL `korenet_fabric.public.payment_mirror_tranches`

- Written by `KorePaymentMirror.Module/Services/PostgresTrancheRepository.cs`
  (`UpsertAsync`), wired in `KorePaymentMirror.Module/Program.cs:24-29` from
  `ConnectionStrings:PostgresConnection` / `MirrorDb` /
  `ConnectionStrings__PostgresConnection`.
- Hash columns: `tx_hash_mint`, `tx_hash_settle`, `tx_hash_redeem`,
  `tx_hash_proceeds` (+ `receipt_nft_token_id`).
- Table is enumerated in `db/migration-specs/consolidated.spec.json:2848` —
  it is the ONLY `payment_mirror_tranches` table in the consolidated schema.
- **This is the store the fabricated hashes were persisted into.** The legacy
  fallback emitted `0x` + sha256(method+payload); post-fix emissions are
  `SIMULATED-PLACEHOLDER-` + sha256 (self-describing, non-hex).

### 1.2 Other candidate surfaces checked — no local tranche data found

| Surface | Result |
|---|---|
| Repo-wide search for `SIMULATED-PLACEHOLDER` | Only `KorePaymentMirrorChainClient.cs` (the fix itself) + fleet docs. **Zero persisted occurrences in tracked files.** |
| Repo-wide search for `tx_hash_mint` / `txHashMint` / `payment_mirror_tranches` in data files (.json/.jsonl/.csv/.sql) | Only schema/code/spec references — **no tranche data dumps or seeds exist in the repo.** |
| `services/escrow-mirror-sync/` | Retired Postgres→SQL mirror for `escrow.EscrowSettlements`; unrelated table, no tx-hash columns. Disabled in Helm. |
| `services/shared/escrow_settlement_submitter.py` | Real on-chain submitter; refuses without verified bank ack — not a placeholder source. |
| `.wt-pr2`, `.wt-unified-build`, `kapi-ctx2`, `_acr-*` worktree/context copies | Contain `SqlTrancheRepository.cs` variants pointing at the **same** `korenet_fabric.payment_mirror_tranches` table — same store, not additional stores. |
| Local `.db`/`.sqlite` files (`symbolic/data/ledger.db`, `estate/sql/estate_audit.db`, etc.) | Ledger/estate audit stores — no tranche schema. |
| Service Bus `PaymentMirrorEvents` | Events published downstream of tranche writes (`KorePaymentMirror.Module/Events/`) — not file-scannable; any event carrying a placeholder hash is downstream of the same DB rows and is covered by quarantining the source rows + rejecting the hash as evidence. |

**Conclusion:** the only store requiring cleanup is
`korenet_fabric.public.payment_mirror_tranches`. No local file store contains
tranche records (verified by full-repo scan, §3).

---

## 2. The tool — `Scripts/reconcile_simulated_placeholder_hashes.py`

### Classification (per hash field)

| Class | Meaning | Evidence-invalid? |
|---|---|---|
| `absent` | NULL/empty | no |
| `placeholder_marked` | `SIMULATED-PLACEHOLDER-*` (post-fix marker) | **yes** |
| `chain_hash_unverified` | `0x[0-9a-f]{64}` or bare 64-hex — shape shared by legacy fallbacks AND real KoreChain hashes | suspect until chain-proven |
| `placeholder_legacy_0x` | reserved: deterministic re-derivation (generally impossible — the hashed payload included the per-call LICK signature) | yes |
| `nonstandard` | anything else (`placeholder`, `N/A`, …) | **yes** |

Note: the legacy fallback is **deterministic but not re-derivable offline** —
the hashed payload contains `lickSignature`, which is not persisted with the
tranche. Therefore every `0x`-shaped hash is treated as *unverified* and must
be proven against KoreChain (`--verify-chain`) or quarantined.

### Recommended actions

- Any record containing a definitely-invalid hash → `QUARANTINE_NON_AUTHORITATIVE`.
- `0x`-shaped hashes only → `VERIFY_AGAINST_CHAIN` (resolves to `LEAVE` if the
  KoreChain tranche lookup confirms, else `QUARANTINE_NON_AUTHORITATIVE`).
- All-empty → `LEAVE`.

### Modes

- **Default = report-only dry-run.** Scans Postgres (if DSN configured) + local
  files; writes `W5-RECONCILER.json`. **No mutations ever in this mode.**
- `--verify-chain` — best-effort `GET {KoreChain}/contracts/korepaymentmirror/{contract}/tranches/{uetr}`
  per UETR (mirrors `KorePaymentMirrorChainClient.GetTrancheAsync`). Needs
  `--contract` / `KOREPAYMENTMIRROR_CONTRACT`.
- `--apply --confirm APPLY` — **owner-approved only.** Creates
  `payment_mirror_tranche_quarantine` + `payment_mirror_tranche_reconciliation_audit`,
  NULLs evidence-invalid hash columns, records every change in one transaction.
  File stores are **never mutated** — remediation SQL is emitted instead.

### Usage

```bash
# report only (DB skipped without DSN; file scan always runs)
python Scripts/reconcile_simulated_placeholder_hashes.py

# with the fabric DB (owner-held credentials)
KORENET_FABRIC_PG_DSN="host=... dbname=korenet_fabric user=... password=... sslmode=require" \
  python Scripts/reconcile_simulated_placeholder_hashes.py --verify-chain --contract <addr>

# owner-approved live cleanup
python Scripts/reconcile_simulated_placeholder_hashes.py --apply --confirm APPLY
```

---

## 3. Verification results (this workstation, 2026-11-24)

- `python -m py_compile Scripts/reconcile_simulated_placeholder_hashes.py` — **OK**.
- Synthetic-fixture test (marked placeholder + `0x` hash + clean record):
  classification, evidence-invalid flagging, and
  `QUARANTINE_NON_AUTHORITATIVE` vs `VERIFY_AGAINST_CHAIN` routing all correct.
- Full-repo file scan (~111k candidate files, byte-prefiltered):
  **0 records with tranche hash fields found in any local file store.**
- Postgres scan: **could not run from this workstation** — the only available
  credential (`KORENET_CRM_PG_CONNECTION_STRING`, korenetprog server)
  fails password auth for `bryanadmin` on both `korenet_crm` and
  `korenet_fabric`. The production run must be executed with a valid
  `KORENET_FABRIC_PG_DSN` (Key Vault / owner-held).

**Placeholder records found locally: 0** — but this is *not* evidence the
production table is clean; the pre-fix code demonstrably persisted fabricated
`0x` hashes whenever the KoreChain gateway was unreachable, and the table is
live. The authoritative count requires the DB scan.

---

## 4. Downstream truth impact

Any tranche row carrying a placeholder/unverified hash is flagged
`evidence_invalid` in the report. Per `services/shared/payment_truth.py`:

- `BENEFICIARY_CREDIT` and `END_TO_END` facts must never cite these hashes as
  `evidence_ref` — a fabricated hash is an assertion, not evidence.
- Settlement-status / beneficiary-credit surfaces consuming
  `tx_hash_*` must treat flagged rows as **NON_AUTHORITATIVE** and reject them
  until a real KoreChain transaction is proven (`--verify-chain` → `LEAVE`).

---

## 5. Stores requiring owner-approved cleanup

| Store | Action | Gate |
|---|---|---|
| `korenet_fabric.public.payment_mirror_tranches` (tx_hash_mint/settle/redeem/proceeds) | `--apply --confirm APPLY` after a valid-DSN report run; quarantines + NULLs invalid hashes | **Owner approval required** — live DB mutation |
| Any file store surfaced by a future `--scan-root` run containing tranche records | Emit remediation SQL; manual/owner-applied | Owner approval (source files are never auto-mutated) |
| Service Bus `PaymentMirrorEvents` already published with placeholder hashes | Consumers must reject `SIMULATED-PLACEHOLDER-*` / unverified `0x` evidence_refs; no store mutation possible/needed | Covered by truth-control enforcement |

**Outstanding owner actions:**
1. Provide/confirm a working `KORENET_FABRIC_PG_DSN` and run the report mode.
2. Review `W5-RECONCILER.json`; run `--verify-chain` for `0x`-hash rows.
3. Approve `--apply --confirm APPLY` for confirmed-placeholder rows.
