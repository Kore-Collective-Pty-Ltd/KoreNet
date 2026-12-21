# W15-GRPC-DIRECT — in-process gRPC stub dispatch guard wave

**Scope:** every `*.py` under repo root, `Scripts/**`, `korenet_infrastructure/**`,
`services/**` (test files excluded) carrying `import grpc`,
`grpc.insecure_channel`/`secure_channel`, `unary_unary`, or `channel_ready_future`.
Cross-checked against the W13-B05 residual list ("~8 files with direct gRPC stub
calls") and the W13/W14 subprocess/grpcurl residuals.

**Guard class:** `_w12_post`/`_w12_guarded_run` cover HTTP and subprocess rails
only. In-process unary RPCs on `grpc.Channel` objects bypassed every guard.
This wave adds a per-file `_w12_grpc_call(call, rpc_name, endpoint,
instruction)` helper — claim → dispatch → finish via
`Scripts/payment_idempotency.py::PaymentGuard` (durable `JsonlDedupeStore`,
channel=`"w15-grpc"`). Outcome classification mirrors
`Scripts/fabric_ops/_grpc_guard.py` code sets:

- RPC returned → `acknowledged`
- `grpc.RpcError` with definitive status (`INVALID_ARGUMENT`, `NOT_FOUND`,
  `UNIMPLEMENTED`, `FAILED_PRECONDITION`, `PERMISSION_DENIED`,
  `UNAUTHENTICATED`, `ALREADY_EXISTS`, `OUT_OF_RANGE`) → `rejected`
  (safe to retry another attempt)
- `UNAVAILABLE`/`INTERNAL`/`DEADLINE_EXCEEDED`/`UNKNOWN`/`CANCELLED`/
  `ABORTED`/`RESOURCE_EXHAUSTED`/`DATA_LOSS`, unparseable `RpcError`, or any
  non-gRPC exception → `indeterminate` (reconcile, never auto-resubmit)

Instruction hashing reuses the file's existing `_w12_pid`/`_w12_stable`
machinery; the protobuf request is serialised via
`google.protobuf.json_format.MessageToDict(preserving_proto_field_name=True)`
(fallback: bounded `str(request)`), so volatile keys (uetr, idempotency_key,
timestamps, per-run ids) are stripped before the digest — reruns of the same
economic instruction dedupe; mutated instructions raise `PaymentConflict`.

## Sites found and wired (23 files, 29 call sites)

| File | RPC(s) wrapped | Notes |
|---|---|---|
| `execute_2.5m_zar_dr_li_strydom_absa_nostro.py` | `ExecuteTreasuryTransfer` | insecure_channel→stub |
| `execute_2b_hireonevet_fabric_grpc_REAL.py` | `ExecuteTreasuryTransfer` | |
| `execute_2b_real_grpc_production.py` | `ExecuteTreasuryTransfer` | secure+insecure channel paths share one stub call site |
| `execute_2b_usd_wire_jpmorgan_production.py` | `ExecuteTreasuryTransfer` | |
| `execute_34k_zar_dr_strydom_omega_infinity_plus_plus.py` | `ExecuteTreasuryTransfer` | inside retry loop — each attempt re-claims; duplicate/indeterminate raises before dispatch |
| `execute_34k_zar_grpc.py` | `ExecuteTreasuryTransfer` | |
| `execute_34k_zar_portforward.py` | `ExecuteTreasuryTransfer` | |
| `execute_49_5m_eur_grpc_fabric.py` | `ExecuteTreasuryTransfer` | fabric-data endpoint |
| `execute_49_5m_eur_pt_strategis_s2siban_grpc.py` | `ExecuteE2EPayment` (OmniversalOrchestrator) | request var `payment_request` |
| `execute_4x1_7t_grpc_final.py` | `ExecuteE2EPayment` | per-payment loop; site+digest distinguish legs |
| `execute_50k_zar_bw_maiden_grpc_fabric_final.py` | `ExecuteWiseGbpTransfer` + HTTP fallback `requests.post` | **file had NO guard block** — full `_w12_*` + `_w12_post` + `_w12_grpc_*` block inserted; fallback posts now `_w12_post`-guarded |
| `execute_absa_settlements_via_grpc.py` | `ProcessSettlement` (koresettlement) | class method; module-level helper resolves fine |
| `execute_all_3_transfers_via_grpc_fabric.py` | `ExecuteE2EPayment` | `GenerateComprehensiveReportPack` left unguarded — report RPC, non-money |
| `execute_all_six_grpc_fabric.py` | `ExecuteWiseGbpTransfer` | |
| `execute_all_six_grpc_fabric_with_token.py` | `ExecuteWiseGbpTransfer` | |
| `execute_card_5456_kcsa_vault_grpc_pairing.py` | `DissolveCardVaultLink`, `PairCardWithVault`, `SyncCardToLedger`, `LoadCardWithSettlement`, `RegisterPANWithIssuer` | `GetCardDetails` left unguarded — read-only RPC |
| `execute_dual_payment_grpc_fabric.py` | `ExecuteTreasuryTransfer` ×2 (FNB 50K ZAR + Chase $2B legs) | distinct endpoints/instructions → distinct payment_ids |
| `execute_fnb_689333_grpc_fabric.py` | `ExecuteTreasuryTransfer` | W13-B05 flagged file; HTTP leg was already `_w12_post`-guarded, gRPC leg now claimed |
| `execute_fnb_689333_internal_grpc.py` | `ExecuteTreasuryTransfer` | localhost:50051 internal variant |
| `execute_omega_dual_payments_grpc_fabric.py` | `ExecuteTreasuryTransfer` | |
| `execute_real_s2siban_49_5m_eur_pt_strategis.py` | `ExecuteE2EPayment` | |
| `execute_real_s2siban_via_fabric_payments.py` | `ExecuteTreasuryTransfer` | |
| `execute_swift_via_fabric_grpc.py` | `ExecuteTreasuryTransfer` (`transfer_type=SWIFT_MT103`) | |

## Enumerated but SKIPPED (with reason)

**Channel opened, no RPC ever invoked (simulated/prepare-only — nothing to claim):**
- `execute_grpc_fabric_card_resync.py` — `insecure_channel` opened, prints
  "gRPC call completed successfully" with **no stub invocation** (no RPC bytes sent).
- `execute_infinite_power_zaheer_vault_card_operations.py` — same pattern:
  channel + `time.sleep(2)` + success print, no stub call.
- `execute_card_5456_comprehensive_repair.py`, `execute_comprehensive_vault_card_operations.py` —
  channel readiness probes / simulated `execute_grpc_operation` (sleep + print).
- `execute_965m_grpc_fabric.py`, `execute_6_8t_usdt_grpc_fabric.py`,
  `execute_2500btc_grpc_fabric.py`, `execute_via_grpc_fabric.py`,
  `execute_grpc_fnb_transfer.py`, `execute_pacs008_grpc.py`,
  `execute_100btc_grpc_fabric_production.py`, `execute_4x1_7t_grpc_omniversal.py`,
  `execute_omega_infinity_grpc_fabric.py` — channel/connectivity check only;
  actual money dispatch goes via `_w12_post`-guarded HTTP or W14-guarded
  grpcurl subprocess (or is explicitly stub-not-generated).

**Non-money RPCs (exclusion rule — read/report/health/reflection only):**
- `Scripts/generate_pay_pack_v777_all_deals.py`, `Scripts/resync_all_payments_with_kip.py` — `ListPayments`
- `generate_comprehensive_report.py`, `post_settlement_monitoring.py` — `GeneratePostPaymentReport`
- `execute_all_3_transfers_via_grpc_fabric.py` — `GenerateComprehensiveReportPack` (same file, report leg only)
- `global_transaction_scan_and_repair.py` — `ListTransactions`
- `execute_card_5456_kcsa_vault_grpc_pairing.py` — `GetCardDetails`
- `korenet_infrastructure/fabric/client.py` — `GetSettlement`, `HealthCheck`
- `execute_omega_infinity_grpc_fabric.py` — `ServerReflectionInfo`

**Simulated "dispatch" (payload built + printed/filed, no RPC or HTTP sent):**
- `execute_all_six_grpc_internal.py::execute_transfer_grpc` — prints "Submitted", returns True; no channel use.
- `execute_100btc_direct_grpc.py::execute_grpc_transfer` — writes `/tmp/*.json` only.
- `execute_capitec_credit_line_grpc.py` — `grpc_channel = None`, never connected; `run()` is signature-prep only.
- `execute_global_workflows_grpc.py`, `execute_joubert_bfj_maiden_vault_card_operations.py`,
  `enforce_full_lick_chain_strydom_payment.py`, `redirect_hsbc_linglan_to_xinhao_escrow_settlement.py` —
  `import grpc` present but no channel/stub usage (subprocess/http legs already W13/W14-guarded or absent).

**Different transport/surface (out of this wave's guard class):**
- `execute_payments_direct_db_grpc.py` — money legs are `psycopg2` direct DB
  writes + `_w12_post` settle fallback; no gRPC stub dispatch (DB-write guard
  is a separate residual class).
- `services/external_integrations/providers/muntaha_grpc_service.py` —
  **servicer (server-side)** implementation, not a client dispatch.
- `services/database/database_service.py`, `services/database/fabric_first_database_service.py`,
  `services/external_integrations/fabric_first_external_integration_service.py` —
  matched on `import grpc`/`unary_unary` via generated-stub imports or
  Hyperledger `hfc.fabric` usage; no KoreNet money RPC dispatch sites.
- `database_service_pb2_grpc.py`, `koresettlement_pb2_grpc.py`,
  `payments_pb2_grpc.py`, `postpaymentreport_pb2_grpc.py`,
  `services/external_integrations/providers/muntaha_deposit_rail_pb2_grpc.py` —
  generated protobuf stub definitions (contain `unary_unary` by construction).
- `check_grpc_service.py` — localhost diagnostic probe.
- `monitor_jpmorgan_chase_forced_credits_post_settlement.py` — post-settlement
  read-only monitor (aiohttp), non-money.
- `Scripts/build_universal_estate.py`, `Scripts/execute_absa_12m_zar_domestic_eft_fnb_treasury.py`,
  `Scripts/execute_elain_pappas_1b_usd_fedwire_jpm_treasury.py` — matched on
  incidental grpc/subprocess strings; money dispatch is guarded HTTP or
  non-gRPC subprocess already covered by earlier waves.
- `register_spartan_barclays_grpc.py`, `execute_kore_fnb_vault_grpc.py`,
  `execute_fnb_awanprop_1b_grpc_production.py`, `execute_global_workflows_grpc.py`,
  `execute_real_emergency_transfers_all_{methods,four_methods}.py` —
  W13-B05/W14-flagged files whose money legs are **grpcurl/kubectl subprocess**
  dispatches already wrapped in `_w12_guarded_run`/`_w11_claim`; verified no
  residual in-process stub path remains.

## Deferred / flagged for owner

- `korenet_infrastructure/fabric/client.py::FabricDataClient.create_settlement`
  / `update_settlement_status` — settlement-record mutations over the canonical
  Fabric `DatabaseService` gRPC client. This is shared infrastructure (not an
  execute script); `PaymentGuard` lives in `Scripts/` and cannot be imported
  into the infrastructure layer without a layering violation. **Recommendation:**
  promote the idempotency guard to `services/shared/` (alongside
  `payment_truth.py`) and wire claim→dispatch→finish at this client boundary
  or at its service callers. Not wired this wave — documented, not silently
  claimed.

## Receipts

- `python -m py_compile` — **23/23 touched files pass, 0 failures**
  (run after all edits; includes the 243-line guard-block insertion in
  `execute_50k_zar_bw_maiden_grpc_fabric_final.py`).
- Post-edit sweep: every remaining `stub.<MoneyRPC>(` match in scope is inside
  a `_w12_grpc_call` lambda — zero unguarded in-process money stub calls remain
  in the enumerated set.
- No `BeneficiaryCredit` minted; no commits made; `*.py` + this report only.
