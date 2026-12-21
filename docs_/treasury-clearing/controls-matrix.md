# Controls Matrix — Treasury Clearing Core

Maps each control to its enforcing module and the test(s) that prove it. All tests
live in [`tests/test_treasury_clearing.py`](../../tests/test_treasury_clearing.py)
(82 passing).

| Control | Doctrine | Enforcing module / function | Proving test(s) |
|---|---|---|---|
| Exact money (no rounding) | never round money | `money.parse_amount` (Inexact trap) | `test_parse_amount_exact`, `test_parse_amount_rejects_overprecision` |
| Segregated domains (immutable) | domain separation | `domains.DomainRegistry` | `test_domain_immutability`, `test_duplicate_sweep_target_rejected` |
| Mandatory clearing (zero-daily) | all flows via clearing | `clearing.ClearingControlOrchestrator` | `test_full_inbound_then_outbound_pipeline`, `test_eod_sweep_zeros_operational_and_concentrates_core` |
| Settle before post | settle-before-ledger | `clearing.settle` → `clearing.post` | `test_full_inbound_then_outbound_pipeline` |
| No-bypass gate | no direct execution | `gate.NoBypassTransactionGate` | `test_no_bypass_gate_blocks_settle_without_clear` |
| Treasury purity | no op noise on core | `policy.assert_purity` | `test_purity_blocks_operational_touching_core`, `test_policy_rejected_flow_transitions_to_rejected` |
| Payroll ring-fence | payroll isolation | `policy.assert_payroll_ringfence` | `test_payroll_ringfence_blocks_cross_domain`, `test_payroll_flow_must_originate_from_payroll_domain` |
| Domain-separation matrix | governed routing | `policy.assert_domain_matrix` | `test_domain_matrix_rejects_illegal_pair` |
| Intraday funding (prefund) | fund before settle | `clearing.clear` funding check | `test_outbound_without_funding_holds` |
| UETR canonical (36 alnum) | UETR format | `uetr.UetrService` | `test_uetr_generate_is_36_alnum`, `test_uetr_normalize_rejects_uuid_hyphen_form` |
| Intraday liquidity | real-time positions | `liquidity.IntradayLiquidityPositionService` | `test_liquidity_positions_reconcile` |
| EOD sweep / ZBA | concentrate to core | `sweep.EndOfDaySweepEngine` | `test_eod_sweep_zeros_operational_and_concentrates_core` |
| Cutoff / calendar | operating windows | `calendar.OperatingCalendarService` | `test_calendar_business_day_and_cutoff`, `test_calendar_weekend_rolls_to_monday` |
| Rail decisioning | eligibility + score | `routing.RailDecisionEngine` | `test_routing_selects_instant_for_instant_urgency`, `test_routing_no_eligible_rail_fails_closed` |
| Settlement queue / release | prioritized release | `queue.SettlementQueueEngine` | `test_queue_holds_when_rail_closed_then_releases_when_open`, `test_queue_priority_orders_high_before_normal` |
| ISO 20022 canonical | native messaging | `iso20022.Iso20022Serializer` | `test_iso_pain001_contains_uetr_and_amount`, `test_iso_camt053_roundtrip` |
| Five-layer reconciliation | multi-layer recon | `reconciliation.MultiLayerReconciliationEngine` | `test_reconciliation_passes_clean_state`, `test_reconciliation_bank_layer_matches_and_breaks` |
| Exception workbench | governed intervention | `exceptions.ExceptionWorkbench` | `test_workbench_lists_held_and_retry_recovers`, `test_workbench_resolve_marks_resolved` |
| Liquidity forecasting | cash projection | `forecasting.LiquidityForecastEngine` | `test_forecast_projects_scheduled_flows`, `test_forecast_confidence_weighting_and_shortfall` |
| Liquidity stress | scenario testing | `stress.StressTestEngine` | `test_stress_settlement_spike_worsens_min`, `test_stress_payroll_concentration_injects_outflow` |
| Dead-letter / replay | recovery | `deadletter.RetryReplayEngine` | `test_deadletter_retry_succeeds_second_time`, `test_deadletter_exhausts_to_dead_and_resync_plan` |
| Counterparty / corridor exposure | exposure view | `exposure.ExposureEngine` | `test_exposure_by_counterparty_and_corridor`, `test_exposure_limits_and_drift` |
| Settlement cost / fees | fee analytics | `fees.FeeAnalyticsEngine` | `test_fee_analytics_aggregates_costs`, `test_fee_analytics_fx_friction_on_cross_corridor` |
| Rollback / fallback | migration safety | `migration.MigrationController` | `test_migration_rollback_and_route`, `test_migration_rollback_triggers_from_recon_fail` |
| Beneficiary validation | data quality | `beneficiary.BeneficiaryValidator` | `test_iban_mod97_validation`, `test_beneficiary_hard_failures` |
| Batch payout | throughput + idempotency | `payout.BatchPayoutPipeline` | `test_payout_batch_executes_and_dedupes`, `test_payout_batch_isolates_failures` |
| Multi-party settlement | explicit workflow | `multiparty.MultiPartyWorkflow` | `test_multiparty_full_lifecycle`, `test_multiparty_allocations_must_sum_exactly` |
| Instant readiness | RTP readiness | `instant.InstantPaymentReadinessEngine` | `test_instant_readiness_ready_when_funded_and_approved`, `test_instant_readiness_blocks_when_no_instant_rail` |
| Bank connectivity | adapter layer | `adapters.BankConnectivityAdapter` + registry | `test_reference_adapter_initiate_payment_governed`, `test_registry_strict_mode_refuses_non_production_adapter` |
| Event telemetry | never silence errors | `telemetry.TelemetryEmitter` | exercised across pipeline tests (state-change + error events) |
| KPIs / validation dashboard | operational visibility | `service.validation_kpis` | `test_validation_kpis_shape` |

## Error-routing categories (Service Bus)

| Category | Topic | Raised by |
|---|---|---|
| settlement | `korenet-settlement-errors` | clearing, gate, queue, recon, money |
| compliance | `korenet-compliance-errors` | policy (purity, ring-fence, matrix), registry |
| infrastructure | `korenet-infrastructure-errors` | bank adapters, migration triggers |
