# W16-KUBECTL-FIX — close the kubectl-exec classifier gaps from W15-KUBECTL-REMOTE

**Agent:** W16-KUBECTL-FIX (wave 16)
**Branch:** `fix/omega-portal-img`
**Scope:** wire the 3 confirmed fail-open money sites, verify/wire the 27-file
unwired fleet gap, and close the heredoc / `python3 -c` / psql pass-through
classifier misses documented in `W15-KUBECTL-REMOTE.md`.

## What changed (mechanism)

The W14 `_w12_is_money_argv` kubectl branch was byte-identical (modulo `_w11_`/
`_w12_` prefix) in all 84 injected copies. It was replaced fleet-wide with a
W16 branch (`.w15tmp/w16_lib.py::branch_for`) that classifies on the **embedded
remote payload**, which is present verbatim in argv for every affected site:

1. **Payload-write claims** — `cat >` / `cat <<` heredocs, `echo >`,
   `printf >`, `tee` staging commands are no longer blanket pass-through.
   They are claimed when the staged content is money-bearing
   (`_kexec_transport` AND `_kexec_money`), so the instruction hash binds the
   exact payload bytes a later exec runs. Pure JWT/token generators
   (`jwt.encode` / `import jwt` / `gen_jwt` markers, no transport signature)
   and non-money writes stay unclaimed; `cat <file>` reads, `chmod`, `mkdir`
   remain unclaimed.
2. **`python3 -c` remote scripts** — claimed when the inline script carries a
   money transport signature (`requests.post|put|patch|delete`, `urlopen`,
   `urllib.request`, `method=POST`, `-X POST|PUT|PATCH`, `--data`, `--post`,
   `/dev/tcp`, `sendtoaddress|sendmany`, SQL DML) AND money context
   (transfer/vault/escrow/payment/… paths or tables).
3. **psql pass-through narrowed** — `psql`/`pg_isready` argv is still
   pass-through UNLESS it is `psql -c` with `INSERT INTO` /
   `UPDATE <t> SET` / `DELETE FROM` on money-bearing tables.
4. **dotnet state-verb coverage** (W15 "borderline" band) — `vault sync`,
   `vault sync-master`, `vault reinstate(-pairings)`, `vault initialize` now
   classify money in both the kubectl branch and the local-dotnet branch,
   matching the files where these verbs were already claimed via arg
   substrings. `balance verify` over-claim and `lick get-hmac-key` /
   `swift mt99` non-claims are unchanged (documented W15 dispositions).

Claim mechanics unchanged: `_w12_run` claims `(endpoint, site,
stable(argv))` on `Scripts/payment_idempotency.py` `PaymentGuard` BEFORE
dispatch and finishes acknowledged|rejected|indeterminate AFTER; rc!=0 /
exception → INDETERMINATE; duplicate → fail closed. For string argv the
instruction `argv` is the full command text — heredoc bodies, `python3 -c`
script text and `psql -c` SQL are all inside the hashed instruction.

## Sites wired per class

### (a) 3 confirmed fail-open money sites — now claimed via classifier fix

| File | Site | Remote op | Result |
|---|---|---|---|
| create_sovereign_vaults_server_side_kubectl.py | L632, L709, L774, L832, L889, L956 (post-patch numbering ~L686–L1010) | 6× `kubectl exec -- python3 -c "<script>"` → `requests.post` to vault-create / pair-card / escrow-create / execute-drawdown / create-multi-bridge | `python3 -c` + `requests.post` + `/api/vault|escrow|...` → **money, claimed**; script text is in argv so the hash binds payload. The `jwt_script` `python3 -c` (L612) stays unclaimed (no transport sig). |
| send_50btc_to_okx_production.py | L650 `update_vault_balance` | `kubectl exec postgresql-0 -- psql -c "UPDATE \"Vaults\" SET \"Balance\" = \"Balance\" - <amt> …"` | psql DML on `Vaults`/`Balance` → **claimed**. |
| execute_real_emergency_transfers_server_side_direct.py | ~L908, ~L950 (`luke_db_cmd`, `lara_db_cmd`) | 2× `kubectl exec -- psql -c "INSERT INTO transfers (…)"` | psql `INSERT INTO transfers` → **claimed**. |

### (b) Unwired root *.py fleet gap — 29 files triaged

**Newly wired (12)** — guard block injected (`_w12_run` drop-in +
`_w12_is_money_argv` W16 classifier), `subprocess.run` → `_w12_run`:

| File | Mode | Money sites now covered |
|---|---|---|
| execute_3_REAL_transfers_proper_settlement.py | run (helpers present) | `kubectl exec korenet-toolbox -- sh -c 'curl -X POST … -d <payload>'` per leg — payload already inline in argv |
| execute_3_transfers_via_internal_api.py | run | same `sh -c` curl pattern, `/Transfer/vault-to-account` |
| execute_real_server_side_workflows.py | run | `kubectl exec workflow-executor -- bash -c '<curl -X POST -d payload>'` per workflow step; `apt-get install curl` correctly passes through |
| execute_sarah_payments_corrected.py | run | `bitcoin-cli` via `kubectl exec` (`sendtoaddress` claimed, `getbalance` etc. pass) |
| execute_sarah_payments_fixed.py | run | same bitcoin-cli rail |
| execute_sarah_payments_final.py | full (HELPER+block) | same bitcoin-cli rail, previously completely unguarded |
| sync_master_wallet_balance.py | full | `psql -c "INSERT INTO vaults … ON CONFLICT DO UPDATE"` claimed; table-check SELECT + `kubectl get pods` pass. NOTE: file is RETIRED (`raise RuntimeError` at L8) — wired for provenance/hardening only. |
| sync_vault_balance_with_password.py | full | `psql -c` upsert `INSERT INTO vaults … ON CONFLICT` claimed; CREATE TABLE / SELECT verify pass. Also RETIRED. |
| apply_vault_feature_flags.py | full | `psql -c "INSERT INTO \"BankAccountPairings\" … VaultId/Escrow/LedgerSync …"` claimed; inventory SELECT passes |
| create_vaults_direct_db.py | full | `psql -c "INSERT INTO \"Vaults\" …"` vault creation claimed |
| generate_vault_feature_flags_inventory.py | full | SELECT-only inventory — guard present, classifier correctly passes all reads |
| send_citibank_ny_welcome_emails.py | full | `kubectl exec -- curl -X POST … -d <body>` to `/api/v1/bank-onboarding/welcome-email` — **over-claimed** (notification endpoint, not money movement; fail-safe direction, noted) |

**Verified already guarded (6)** — no change needed:

- `create_abn_amro_sovereign_vault_400b_eur.py` — W15 guard confirmed:
  `run_kubectl_money_command` → `_w12_guarded_run` wraps the 3 money
  `python3 -c` sites (vault-create L395, gov-escrow L468, sync-master L521)
  with `instr_body=<payload>`; JWT-gen `python3 -c` (L301) correctly uses the
  unguarded `run_kubectl_command`.
- `execute_fnb_100k_grpc_fabric.py` — both `kubectl exec … curl -X POST`
  sites (L466 grpcurl_cmd, L557 settlement_cmd) route through
  `_w12_guarded_run` with site tags + `instr_body`.
- `execute_global_workflows_grpc.py` — 4 kubectl-exec money sites
  (op-1..op-4) via `_w12_guarded_run`; remaining raw `subprocess.run` are
  `kubectl get pods` / `az keyvault secret show` (non-money).
- `execute_definitive_real_emergency_transfers.py` — `_emg_claim` leg-claims
  keyed on full cmd string (W11 verified pattern).
- `execute_real_emergency_transfers_all_four_methods.py` — `_emg_claim`
  around both `dotnet … transfer execute` kubectl legs.
- `execute_real_emergency_transfers_all_methods.py` — `_w10_claim` around
  the kubectl curl leg.

**Skipped — non-money or docstring-only (11):**

`_fix_isins.py`, `_repair_orchestrator_data.py`, `_run_all_orchestrators.py`
(kubectl only in docstrings), `create_sovereign_vaults_server_side.py`
(all money execs commented out; live `env | grep` is non-money),
`check_pod_capabilities.py` (capability probes; `-X GET` + `python3 /tmp/
check_capabilities.py` — read-only), `execute_6_8t_usdt_grpc_fabric.py`
(kubectl mention is a print; dispatch is gRPC), `execute_100btc_grpc_
fabric_production.py`, `execute_card_5456_kcsa_vault_grpc_pairing.py`,
`execute_transfers_from_toolbox.py`, `fund_tyme_card_server_side.py`
(kubectl cp/exec in print instructions only), `repair_all_infrastructure_
comprehensive.py` (`psql SELECT 1`, `redis-cli ping`, `rabbitmqctl`,
secret reads — no money dispatch).

`.w14tmp/wired_all.txt` appended with the 12 newly wired files (now 95
entries).

### (c) Classifier-gap sites in already-wired files (PARTIAL/OPAQUE from W15)

The W16 write-claim closes the payload-binding gap for the 6 affected wired
files — the staging writes are now claimed with the payload in the
instruction hash:

- `execute_emergency_transfers_server_side_final.py` — `cat > /tmp/
  transfer.py` / `Transfer.cs` heredocs (urllib/HttpClient POST bodies)
- `execute_emergency_transfers_server_side_simple.py` — `cat > /tmp/
  transfer.sh` (`/dev/tcp` POST)
- `execute_12_payments_server_side_production.py` — `cat > /tmp/payment_N.py`
  per-payment heredocs
- `execute_50k_zar_internal_pod_execution.py` — `echo '<payment json>' >
  /tmp/transfer_payload.json`
- `execute_vale_bridge_trc20_kubectl.py` — `cat > /tmp/transfer_data.json`
  heredoc (TRC20 payload)

`execute_transfers_server_side_kubectl.py`, `execute_50k_zar_bw_maiden_
server_side.py`, `execute_capitec_vale_bridge_server_side_production.py`,
`execute_escrow_settlement_2b_usd_kubectl.py`, `execute_kore_fnb_vault_
server_side.py`, `execute_production_force_credit_server_side.py` —
`gen_jwt.py` heredoc writes stay **unclaimed** (jwt markers, no transport
signature) — verified by classifier test.

**Remaining PARTIAL (documented, not fully closable client-side):**

- `execute_3_transfers_serverside_internal.py` — `kubectl cp` of a local
  payload file stays pass-through, BUT the exec argv was fixed: `--data
  @/tmp/payload.json` → `--data <payload_json>` so the `_w12_run` claim now
  binds the exact payload bytes (the cp remains as harmless staging).
- `execute_vale_bridge_trc20_kubectl.py` exec leg — `wget --post-file=
  /tmp/transfer_data.json` claim binds the launcher+endpoint; the payload is
  now bound by the companion write claim above (two claims per logical op —
  safe direction).

## Files modified

- **96 `*.py` files** — `_w12_is_money_argv`/`_w11_is_money_argv` kubectl
  branch replaced with W16 version + dotnet state-verb extension
  (84 pre-existing wired copies + 12 newly injected).
- **12 newly wired files** (listed above) — HELPER/run-block injection,
  `subprocess.run` → `_w12_run` renames (21 call sites total).
- `execute_3_transfers_serverside_internal.py` — `--data` payload inlined.
- `.w14tmp/wired_all.txt` — appended 12 entries (scratch artifact).
- `.w15tmp/w16_lib.py`, `.w15tmp/w16_inject.py`, `.w15tmp/w16_inject_results.json`
  — tooling/receipts (scratch).
- Backups of pre-injection files: `.w15tmp/orig_w16/`.

No commits made. No `BeneficiaryCredit` minted.

## Receipts / verification

- Classifier test matrix (18 cases, all pass) run against the patched
  classifier extracted from `create_sovereign_vaults_server_side_kubectl.py`:
  python3 -c money → True; python3 -c jwt → False; psql UPDATE/INSERT
  money tables → True; psql SELECT → False; heredoc transfer script →
  True; heredoc gen_jwt → False; echo JSON payload → True; `echo … 2>&1`
  → False; kubectl get/cp/chmod/cat-read → False; curl/wget/dotnet/
  python3-/tmp unchanged.
- Dotnet verb tests: `vault sync-master|reinstate-pairings|initialize|sync`
  → True; `balance verify` (no settle arg) / `get-vaults` → False.
- `py_compile` clean on all 96 classifier files and all 12 injected files
  (final sweep: 96 files, 0 failures).
- Injection receipts: `.w15tmp/w16_inject_results.json` — WIRED 12,
  FAILED 0, SKIPPED 0.

## Known residual gaps (for the record)

- `kubectl cp` payload staging remains invisible to claims by design
  (content not in argv) — mitigated at the one money site by inlining.
- `psql` DDL (`CREATE TABLE`) on money tables is not claimed (DML-only
  rule) — schema changes, not value movements.
- `send_citibank_ny_welcome_emails.py` welcome-email POSTs are claimed as
  money (over-claim, fail-safe).
- State-verb band now uniform; `swift mt99` and `lick get-hmac-key` remain
  unclaimed per W15 disposition (non-financial / key-read respectively).
