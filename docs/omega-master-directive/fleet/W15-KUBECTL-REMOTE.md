# W15-KUBECTL-REMOTE — kubectl-exec guard correctness-boundary verification

**Agent:** W15-KUBECTL-REMOTE (wave 15)
**Branch:** `fix/omega-portal-img`
**Scope:** verify the W14-SUBPROCESS claim that kubectl-exec money dispatches are
guarded "at the kubectl boundary because the remote script can't be guarded from
the client side." That granularity is only correct if the claimed argv actually
binds the operation that executes remotely.

## Method

1. Enumerated all `kubectl exec` sites in the 83-file `.w14tmp/wired_all.txt`
   list, plus a second pass for list-style argv (`["kubectl", "exec", ...]` on
   separate lines) and `az aks command invoke` wrappers, plus root `*.py` files
   containing `kubectl exec` that are **not** in wired_all (27 files).
2. Re-implemented `_w12_is_money_argv` / `_w12_run_endpoint` verbatim
   (`.w15tmp/classify.py`) and evaluated the **runtime-expanded** argv shape for
   every site (f-string placeholders expand before `_w12_run` sees them).
3. For every money-classified kubectl exec, inspected the remote payload:
   single identifiable op vs. multiple ops vs. opaque/assembled.

## Guard mechanics (verified)

Every wired file routes kubectl through `_w12_run` (directly or via
`run_kubectl_command`/`run_kubectl_exec`/`execute_kubectl_command` helpers;
`execute_production_force_credit_server_side.py` uses the identical `_w11_`
variant). `_w12_run` classifies argv, claims `(endpoint, site, stable(argv))`
on `Scripts/payment_idempotency.py` `PaymentGuard`, finishes
acknowledged|rejected|indeterminate. Non-zero rc / exception → INDETERMINATE.
Non-money argv (kubectl get/describe/env/grep/pip/psql/chmod/cat-heredoc
writes) passes through unclaimed.

**Key boundary fact:** the claim's instruction hash covers the *launcher*
argv. When the money payload lives in a separately-staged remote file
(`/tmp/x.py`, `/tmp/x.sh`, `/tmp/x.cs`, `/tmp/payload.json`), the payload is
written by an **unguarded** `cat >`/`echo >` kubectl exec and is NOT in the
claimed argv.

## Verdict classes

- **VERIFIED** — remote payload is a single identifiable op AND fully present
  in the claimed argv (inline curl/wget `-d` body, single dotnet RPC verb,
  bitcoin-cli verb, `python3 -c` would qualify but see gap G1).
- **PARTIAL** — single op, but payload externalized to an unguarded file write
  or `kubectl cp`; claim cannot distinguish two different payments.
- **OPAQUE** — claim binds only a script launcher (`python3 /tmp/x.py`,
  `dotnet script /tmp/x.cs`, `/tmp/x.sh`); payload entirely in unguarded
  heredoc. Each inspected script body contains exactly ONE dispatch (no
  smuggled multi-dispatch found), but the claim does not prove that.
- **UNCLAIMED** — money-moving kubectl exec the classifier does not flag at
  all (guard gap, fail-open).

## Per-site verdicts — wired files

### VERIFIED — inline single-op remote commands (payload inside claimed argv)

| File | Site | Remote op |
|---|---|---|
| execute_100m_usdt_erc20_standard_bank_infinity_drawdown.py | L1144 | `kubectl exec curl-toolbox -- curl -X POST /api/transfer/crypto-transfer -d <payload>` |
| execute_10btc_server_side.py | L611 | `az aks command invoke` wrapping `kubectl exec deployment/api -- curl -X POST /api/bitcoin-wallet/transfer/t0-release -d <payload>` (claimed via `command invoke` branch) |
| execute_10_payments_server_side_correct_endpoints.py | L893–905 | per-payment `kubectl exec <bastion> -- curl ... -d <payload>` list argv → one claim per payment leg |
| execute_12_payments_bastion_production.py | L943–953 | per-payment `kubectl exec <bastion> -- curl ... -d <payload>` → one claim per leg |
| execute_12_payments_server_side_production_curl.py | L968+ | `kubectl exec <bastion> -- curl -X POST <url> -d <payload>` per payment |
| execute_49_5m_eur_pt_strategis_s2siban_grpc.py | L758–870 | `kubectl exec -- curl -X POST /api/transfer/nostro-transfer -d <payload>` |
| execute_50k_zar_bw_maiden_server_side.py | L635, L678, L723 | 3× `kubectl exec -- curl -X POST` (forced-credit/apply-all, mt199-nudge, vault/release-workflow), each single POST, payload inline |
| execute_50k_zar_bw_maiden_server_side_final.py | L578 | `kubectl exec -- sh -c "curl -X POST /api/transfer/fnb-from-vault -d <payload>"` — expanded argv contains full curl (verified classifier on runtime argv) |
| execute_50k_zar_internal_pod_execution.py | L589, L605 | `wget --post-data='<payload>' ... /api/transfer/fnb-from-vault` + 3-endpoint fallback loop — payload inline per leg |
| execute_absa_settlements_server_side.py | L588 | `kubectl exec -- curl ... -X POST -d <payload>` |
| execute_capitec_vale_bridge_server_side_production.py | L678 | `kubectl exec -- curl -X POST -d <payload>` (gen_jwt.py exec L665 is non-money, correctly unclaimed) |
| execute_deutsche_bank_49m_eur_cis_project_holding_omnifinal_mx_t0.py | L1545 | `kubectl exec -- sh -c "<curl -X POST /api/transfer/execute -d <payload>>"` |
| execute_deutsche_bank_50k_eur_vanderlinden_omnifinal_mx_t0.py | L1492 | same `sh -c` curl pattern, single POST |
| execute_deutsche_bank_multipayment_kompenza_278m_eur.py | L1297 | `kubectl exec -- sh -c "<curl POST -d>"` per payment |
| execute_emergency_transfers_server_side_final.py | L739 | `kubectl exec -- wget --method=POST --body-data='<payload>' /api/transfer/{endpoint}` |
| execute_escrow_settlement_2b_usd_kubectl.py | L701 | `kubectl exec -- curl -X POST -d <payload>` |
| execute_kore_fnb_vault_server_side.py | L482 | `kubectl exec -- curl -X POST -d <payload>` |
| execute_omega_infinity_pp_all_lick.py | L659 | `kubectl exec -- curl -X POST <endpoint> -d '<payload>'`; up to 4 endpoints tried sequentially — each is a separate claim, breaks on success |
| execute_production_force_credit_server_side.py | L520 | same curl pattern under `_w11_` guard variant |
| execute_real_emergency_transfers_correct_endpoints.py | L982–983 | 2× literal `kubectl exec -- curl -X POST ... -d '<json>'` (wise-euro-account, nostro-transfer) |
| execute_real_emergency_transfers_corrected_lick.py | L959–960 | 2× `kubectl exec -- curl -s -X POST ... -d '<json>'` |
| execute_transfers_server_side_kubectl.py | L588 | `kubectl exec -- curl -X POST -d <payload>` |
| execute_10btc_direct_bitcoin_core.py | L569 | `kubectl exec -- bitcoin-cli ... sendtoaddress <addr> <amt> ...` |
| execute_50btc_via_bitcoin_core_rpc.py | L542–660 | `exec_bitcoin_cli([...])` → `kubectl exec -- bitcoin-cli sendtoaddress ...` (getbalance/gettransaction/createwallet correctly unclaimed) |
| direct_pair_and_init.py | L574 | `kubectl exec -- curl -X POST /api/BankRegistration/pair-and-initialize -d <payload>` |

### VERIFIED — single dotnet RPC per kubectl exec (verb + all args in argv)

Each is ONE `dotnet KoreNet.API.dll <verb>` (or `dotnet run --project`) per
kubectl exec — a single identifiable remote call, fully hashed.

| File | Sites (lines) | Verbs claimed |
|---|---|---|
| execute_749m_usd_vault_release_workflow.py | 742, 779, 849 | vault release-funds, vault dissolve-pairings, ull broadcast |
| execute_bond_release_workflow.py | 735, 771, 802, 833, 874, 909 | vault release, dissolve-pairings, sync-master, ull broadcast, reinstate-pairings, initialize (all money=True via args) |
| execute_comprehensive_release_implementation.py | 656, 715, 790 | vault release-funds, dissolve-pairings, ull broadcast |
| execute_equity_uganda_vault_release.py | 765, 806, 880 | vault release-funds, dissolve-pairings, ull broadcast |
| execute_wells_fargo_80m_withdrawal_comprehensive.py | 548, 601, 641, 676, 712, 752, 825, 900, 987 | `dotnet run KoreNet.CLI.dll transfer execute`, vault release, dissolve-pairings, sync-master, ull broadcast ×2, vault reinstate-pairings, settlement credit, balance verify (over-claimed: read op, harmless) |
| execute_bond_calls_cis_cz_global_chase.py | 687, 787, 851 | bond execute ×2, ull broadcast |
| execute_chase_company_ledger_settlement.py | 719 | ull broadcast |
| execute_comprehensive_settlement_workflow_with_iron_horse_kip.py | 735, 902, 984, 1075 | settlement reconcile-company-account, lick signoff-release, ull broadcast-settlement, iron-horse settle-available-balance |
| execute_wells_fargo_vault_withdrawal.py | 592 | vault withdraw (money via `--settlement-mode` arg) |
| execute_749m_usd_nostro_server_side.py | 646 | `dotnet KoreNet.API.dll --execute-nostro-transfer ...` |
| execute_real_emergency_transfers_server_side_direct.py | ~654, ~775 | `dotnet run KoreNet.CLI.dll transfer execute-wise-eur` / `execute-nostro-usd` |

### PARTIAL — single op, payload NOT bound in claim argv

| File | Site | Gap |
|---|---|---|
| execute_3_transfers_serverside_internal.py | ~L676–700 | `kubectl exec korenet-toolbox -- curl --data @/tmp/payload.json`; payload staged by unguarded `kubectl cp` (cp is in the pass-through list). Claim covers launcher+endpoint only. |
| execute_vale_bridge_trc20_kubectl.py | L577 | `kubectl exec grpc-bastion -- wget --post-file=/tmp/transfer_data.json <url>`; payload JSON staged by unguarded heredoc write L567 (the write argv DOES contain `transfer_json`, but `cat >` is excluded from classification). |
| execute_50k_zar_internal_pod_execution.py | L575 | `kubectl exec -- dotnet KoreNet.API.dll --execute-transfer /tmp/transfer_payload.json`; payload staged by unguarded `echo '<json>' > /tmp/...` (L569). |

### OPAQUE — launcher-only claim; payload in unguarded heredoc

Remote script bodies were inspected: **each contains exactly ONE dispatch** —
no smuggled multi-dispatch was found. The defect is binding, not multiplicity:
the claimed argv (`python3 /tmp/transfer.py`, `/tmp/transfer.sh`,
`dotnet script /tmp/Transfer.cs`, `python3 /tmp/payment_N.py`) contains only
the path; the instruction hash cannot distinguish two different payments at
the same site (identical pid → second leg fails closed as DuplicateSubmission
— safe direction but functionally over-blocking, and a mutated heredoc would
not be detected).

| File | Sites | Staging write (unguarded) | Remote body |
|---|---|---|---|
| execute_emergency_transfers_server_side_final.py | L787 `python3 /tmp/transfer.py`; L827 `dotnet script /tmp/Transfer.cs` | L784, L823 `cat > /tmp/*.py|.cs << EOF` | one `urllib.request`/`HttpClient` POST to `/api/transfer/{endpoint}` per script |
| execute_emergency_transfers_server_side_simple.py | L678 `/tmp/transfer.sh` | L672 `cat > /tmp/transfer.sh << EOF` (+ chmod L675) | one raw `/dev/tcp` HTTP POST to `/api/transfer/nostro-transfer` |
| execute_12_payments_server_side_production.py | ~L1054 `python3 /tmp/payment_{N}.py` per payment | ~L1026 `bash -c 'cat > /tmp/payment_N.py << EOFSCRIPT'` | one `urllib.request.urlopen` POST per script |

Note: `execute_transfer_server_side` in emergency_final is a 3-tier fallback
(wget → python3 → dotnet script) for ONE logical transfer; each tier is a
separate claim, so up to 3 claims per transfer — each single-op, but the two
script tiers are OPAQUE-bound as above.

### UNCLAIMED money kubectl exec — classifier gaps (fail-open)

| File | Site | Remote op | Why unclaimed |
|---|---|---|---|
| **create_sovereign_vaults_server_side_kubectl.py** | L632, L709, L774, L832, L889, L956 | 6× `kubectl exec -- python3 -c "<script>"` each containing `requests.post` to vault-create / pair-card / escrow-create / execute-drawdown / create-multi-bridge | `python3 -c` matches NO kubectl money signature (`python3?\s+/tmp/` requires /tmp path; no curl/wget/dotnet verb). Verified `is_money=False`. The `-c` script text IS in argv — fully bindable if classified. |
| send_50btc_to_okx_production.py | L650 | `kubectl exec postgresql-0 -- psql -c "UPDATE \"Vaults\" SET \"Balance\" = \"Balance\" - <amt> ..."` | `psql` is in the pass-through regex and `UPDATE` matches no `strong` signature → returns False before dispatch checks. Money DB write unclaimed. |
| execute_real_emergency_transfers_server_side_direct.py | ~L908, ~L950 | 2× `kubectl exec -- psql -c "INSERT INTO transfers (...)"` (Luke EUR, Lara USD fallback legs) | same psql pass-through gap. |

### Borderline unclaimed dotnet state verbs (separate kubectl execs, not smuggled — coverage inconsistency)

Same verb is claimed in one file and not another depending on whether args
happen to contain `settle|nostro|transfer|release-funds|drawdown` substrings:

- `vault sync-master`: unclaimed in execute_749m_usd_vault_release_workflow.py
  L814, execute_equity_uganda_vault_release.py L843,
  execute_comprehensive_release_implementation.py L753; claimed in
  execute_bond_release_workflow.py L802 and wells_fargo_80m L676 (arg-driven).
- `vault reinstate-pairings`: unclaimed L891/L930/L833 in the same three
  files; claimed in bond_release L874 / wells_fargo L752.
- `vault initialize`: unclaimed in 749m L930, equity L971, comprehensive L874
  (`ledger sync`); claimed in bond_release L909.
- `vault sync`: unclaimed, execute_wells_fargo_vault_withdrawal.py L650.
- `swift mt99`: unclaimed, execute_bond_calls_cis_cz_global_chase.py L925
  (MT99 is a free-format SWIFT service message — arguably non-financial).
- `balance verify`: over-claimed as money in wells_fargo_80m L987 (read op;
  `--settlement-id` arg trips `settle`). Harmless direction.
- `dotnet KoreNet.API.dll lick get-hmac-key`: unclaimed in
  execute_real_emergency_transfers_server_side_direct.py (~L660) and
  iron_horse_kip — key read, non-money, correctly unclaimed but sensitive.

## Unwired root *.py kubectl-exec money sites (boundary incompleteness)

27 root files contain `kubectl exec` but are NOT in wired_all. Money-relevant:

| File | Payload | Guard state |
|---|---|---|
| create_abn_amro_sovereign_vault_400b_eur.py | 4× `python3 -c` vault/escrow/sync scripts (L91,185,442,493) | none — same classifier gap as wired sovereign-vaults file |
| execute_fnb_100k_grpc_fabric.py | 2× `kubectl exec -- curl -X POST` (L466, L557) | guard=2 mentions only; verify before relying |
| execute_real_emergency_transfers_all_four_methods.py | 2× `dotnet run KoreNet.CLI.dll transfer execute` (L277, L381) | detail strings suggest W10-style leg claims — verify |
| execute_real_emergency_transfers_all_methods.py | kubectl exec curl vault-to-vault (L230+) | "# W10 guard" comment at L263 |
| execute_real_server_side_workflows.py | `kubectl exec workflow-executor -- bash -c '<curl_cmd>'` (L404) | guard=2 |
| execute_3_REAL_transfers_proper_settlement.py | `kubectl exec -- sh -c '<curl -d payload>'` (L381) | `subprocess.run` direct, no guard |
| execute_3_transfers_via_internal_api.py | `kubectl exec -- sh -c '<curl -d payload>'` (L383) | `subprocess.run` direct, no guard |
| execute_sarah_payments_corrected.py / _fixed.py | bitcoin-cli via `kubectl exec` (L451/L446) | mixed guard state |
| execute_global_workflows_grpc.py | own `_w12_guarded_run(cmd, site_tag)` variant (L288) | variant guard, per-leg site tags |
| execute_6_8t_usdt_grpc_fabric.py | kubectl exec on fabric-data pod (L105) | guard=0 |
| execute_definitive_real_emergency_transfers.py | 2× kubectl exec curl vault-to-vault (L276–277) | own W11 leg-claim (`is_money_leg` + `_emg_claim`) — VERIFIED pattern, claims keyed on full cmd string |
| sync_master_wallet_balance.py | `psql -c "<sync_sql>"` vault balance sync (L67) | none — money DB write |
| sync_vault_balance_with_password.py | `psql -c` create/upsert/verify (L72,102,116) | none — money DB write |
| apply_vault_feature_flags.py / create_vaults_direct_db.py / generate_vault_feature_flags_inventory.py | `kubectl exec -- psql` SQL exec helper | none |
| check_pod_capabilities.py, repair_all_infrastructure_comprehensive.py | capability probes / psql SELECT 1 / redis ping / rabbitmqctl | non-money, correctly unguarded |
| _fix_isins.py, _repair_orchestrator_data.py, _run_all_orchestrators.py, execute_100btc_grpc_fabric_production.py, execute_card_5456_kcsa_vault_grpc_pairing.py, fund_tyme_card_server_side.py, send_citibank_ny_welcome_emails.py, execute_transfers_from_toolbox.py, create_sovereign_vaults_server_side.py, execute_sarah_payments_final.py | docstring/print instructions or commented-out curls only | n/a |

## Remote-script deployability (step 4)

Every staged remote script in the OPAQUE/PARTIAL sites is an **ephemeral
`/tmp/*` artifact written by heredoc inside the same run** — none is an
in-repo deployable file, so remote-side `payment_idempotency.py` injection is
NOT applicable (there is no stable remote artifact to patch; the pod
filesystem is scratch space). Per task rule: documented as owner action.

**Recommended fix (client-side, no remote dependency):** the payload IS
visible client-side inside the staging argv. Extend `_w12_is_money_argv`'s
kubectl branch so `cat >`/`echo >`/`bash -c 'cat >'` writes whose heredoc body
contains dispatch signatures (`requests.post`, `urllib`, `method=POST`,
`-X POST`, `--data`, `sendtoaddress`, `dotnet`, `transfer|payment|settle|
release` paths) are classified money — the write claim then binds the full
payload in its instruction hash. Apply to the 6 affected wired files
(emergency_final, emergency_simple, 12_payments_server_side_production,
50k_zar_internal_pod_execution, 3_transfers_serverside_internal,
vale_bridge_trc20_kubectl) — their `_w12_is_money_argv` blocks are identical
W14-injected copies. Also add `python3?\s+-c` + `requests.post|urlopen` to the
kubectl money signatures (fixes create_sovereign_vaults + abn_amro), and
narrow the `psql` pass-through so `INSERT|UPDATE|DELETE` on money tables is
claimed (fixes the three psql gaps).

## Receipts

- `.w15tmp/classify.py` — verbatim classifier re-implementation; test matrix
  run (python3 -c → False, python3 /tmp/transfer.py → True, dotnet verbs,
  curl/wget, cat-heredoc → False, psql → False, etc.).
- `.w15tmp/cmds.json`, `.w15tmp/extract_out.txt` — per-site extracted command
  blocks with money=True/False and dispatch counts.
- `.w15tmp/kexec_dump.txt` — all `kubectl exec` lines per wired file.
- `.w15tmp/root_kexec.txt` — 111 root *.py files containing `kubectl exec`.

## Files modified

None (report only, per constraints). No `*.py` repo files touched → nothing to
`py_compile`. Analysis artifacts under `.w15tmp/` are scratch, not committed.

## Bottom line

The kubectl-boundary claim is **correct for ~35 sites** where the remote
command is a single inline op fully present in argv (all inline curl/wget
POSTs, all single-verb dotnet RPCs, bitcoin-cli sends). It is **PARTIAL for 3
sites** (payload externalized via kubectl cp / post-file / payload.json) and
**OPAQUE for 4 site-groups** (heredoc-staged scripts — bodies verified
single-dispatch, but unbound). It is **fail-open for 3 confirmed money sites**
(`python3 -c` vault creation ×6 in sovereign_vaults, psql UPDATE in
send_50btc, psql INSERT ×2 in emergency_direct) plus an inconsistent
state-verb coverage band, and **incomplete at the fleet level**: 27 unwired
root files contain additional kubectl-exec money dispatches, several fully
unguarded.
