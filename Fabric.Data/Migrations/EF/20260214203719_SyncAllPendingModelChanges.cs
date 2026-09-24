using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class SyncAllPendingModelChanges : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "asset_applications",
                columns: table => new
                {
                    application_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    symbol = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    asset_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_class = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    issuer_entity_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    application_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    jurisdictions = table.Column<string>(type: "jsonb", nullable: true),
                    custody_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    issuance_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    redemption_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    supply_policy = table.Column<string>(type: "jsonb", nullable: true),
                    transfer_rules = table.Column<string>(type: "jsonb", nullable: true),
                    risk_declaration = table.Column<string>(type: "jsonb", nullable: true),
                    legal_documentation = table.Column<string>(type: "jsonb", nullable: true),
                    reserve_proof = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_disclosures = table.Column<string>(type: "jsonb", nullable: true),
                    requested_capabilities = table.Column<string>(type: "jsonb", nullable: true),
                    target_platforms = table.Column<string>(type: "jsonb", nullable: true),
                    submission_data = table.Column<string>(type: "jsonb", nullable: true),
                    validation_results = table.Column<string>(type: "jsonb", nullable: true),
                    validation_result = table.Column<string>(type: "jsonb", nullable: true),
                    review_notes = table.Column<string>(type: "jsonb", nullable: true),
                    rejection_reasons = table.Column<string>(type: "jsonb", nullable: true),
                    reviewed_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    submitted_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    validated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    rejected_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_applications", x => x.application_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_audit_log",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    action = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    actor_role = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    from_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    to_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    detail = table.Column<string>(type: "jsonb", nullable: true),
                    policy_evaluation = table.Column<string>(type: "jsonb", nullable: true),
                    ip_address = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    correlation_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    evidence_hash = table.Column<string>(type: "text", nullable: true),
                    is_immutable = table.Column<bool>(type: "boolean", nullable: false),
                    retention_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_audit_log", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "asset_capability_contracts",
                columns: table => new
                {
                    contract_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    settlement_rails = table.Column<string>(type: "jsonb", nullable: true),
                    ledger_requirements = table.Column<string>(type: "jsonb", nullable: true),
                    reporting_obligations = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_controls = table.Column<string>(type: "jsonb", nullable: true),
                    monitoring_controls = table.Column<string>(type: "jsonb", nullable: true),
                    liquidity_features = table.Column<string>(type: "jsonb", nullable: true),
                    monetisation_permissions = table.Column<string>(type: "jsonb", nullable: true),
                    transfer_permissions = table.Column<string>(type: "jsonb", nullable: true),
                    upgrade_roadmap = table.Column<string>(type: "jsonb", nullable: true),
                    risk_report = table.Column<string>(type: "jsonb", nullable: true),
                    contract_signature = table.Column<string>(type: "text", nullable: true),
                    signed_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    signed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    contract_state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    contract_version = table.Column<int>(type: "integer", nullable: false),
                    version = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_capability_contracts", x => x.contract_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_dissolution_records",
                columns: table => new
                {
                    dissolution_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    dissolution_mode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    dissolution_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    threshold_signatures = table.Column<string>(type: "jsonb", nullable: true),
                    ledger_entry_hash = table.Column<string>(type: "text", nullable: true),
                    supply_at_dissolution = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    circulating_at_dissolution = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    frozen_at_dissolution = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    supply_reconciliation = table.Column<string>(type: "jsonb", nullable: true),
                    reconciliation_report = table.Column<string>(type: "jsonb", nullable: true),
                    target_asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    replacement_asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    balance_migration = table.Column<string>(type: "jsonb", nullable: true),
                    lick_operations_required = table.Column<int>(type: "integer", nullable: false),
                    lick_operations_completed = table.Column<int>(type: "integer", nullable: false),
                    lick_operation_log = table.Column<string>(type: "jsonb", nullable: true),
                    scheduled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    expiry_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    execution_log = table.Column<string>(type: "jsonb", nullable: true),
                    initiated_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    approvals = table.Column<string>(type: "jsonb", nullable: true),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    initiated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_dissolution_records", x => x.dissolution_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_integrations",
                columns: table => new
                {
                    integration_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    integration_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    target_system = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    integration_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    endpoint = table.Column<string>(type: "text", nullable: true),
                    configuration = table.Column<string>(type: "jsonb", nullable: true),
                    config = table.Column<string>(type: "jsonb", nullable: true),
                    health_check_url = table.Column<string>(type: "text", nullable: true),
                    supports_replay = table.Column<bool>(type: "boolean", nullable: false),
                    supports_idempotency = table.Column<bool>(type: "boolean", nullable: false),
                    supports_tracing = table.Column<bool>(type: "boolean", nullable: false),
                    supports_failover = table.Column<bool>(type: "boolean", nullable: false),
                    last_sync_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    last_verified_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_integrations", x => x.integration_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_liquidity_events",
                columns: table => new
                {
                    event_id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    profile_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    operation = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    source_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    currency = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    previous_balance = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    new_balance = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    operation_data = table.Column<string>(type: "jsonb", nullable: true),
                    policy_check = table.Column<string>(type: "jsonb", nullable: true),
                    initiated_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    approvals = table.Column<string>(type: "jsonb", nullable: true),
                    policy_check_result = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    signature = table.Column<string>(type: "text", nullable: true),
                    signature_hash = table.Column<string>(type: "text", nullable: true),
                    is_reversible = table.Column<bool>(type: "boolean", nullable: false),
                    reversed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reversal_reason = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_liquidity_events", x => x.event_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_liquidity_profiles",
                columns: table => new
                {
                    profile_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    liquidity_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    liquidity_sources = table.Column<string>(type: "jsonb", nullable: true),
                    active_sources = table.Column<string>(type: "jsonb", nullable: true),
                    total_liquidity = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    available_liquidity = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    reserved_liquidity = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    frozen_liquidity = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    throttled_liquidity = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    minimum_liquidity_threshold = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    maximum_liquidity_cap = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    throttle_policy = table.Column<string>(type: "jsonb", nullable: true),
                    throttle_config = table.Column<string>(type: "jsonb", nullable: true),
                    rebalance_policy = table.Column<string>(type: "jsonb", nullable: true),
                    rebalance_config = table.Column<string>(type: "jsonb", nullable: true),
                    pool_allocations = table.Column<string>(type: "jsonb", nullable: true),
                    is_throttled = table.Column<bool>(type: "boolean", nullable: false),
                    is_frozen = table.Column<bool>(type: "boolean", nullable: false),
                    last_rebalance_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_liquidity_profiles", x => x.profile_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_monetisation_records",
                columns: table => new
                {
                    monetisation_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    monetisation_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    monetisation_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    counterparty_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    principal_amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    yield_rate = table.Column<decimal>(type: "numeric(10,6)", nullable: false),
                    accrued_yield = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    duration_days = table.Column<int>(type: "integer", nullable: false),
                    terms = table.Column<string>(type: "jsonb", nullable: true),
                    policy_approval = table.Column<string>(type: "jsonb", nullable: true),
                    risk_score_at_creation = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    monitoring_config = table.Column<string>(type: "jsonb", nullable: true),
                    is_revocable = table.Column<bool>(type: "boolean", nullable: false),
                    revoked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    revocation_reason = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    initiated_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    approvals = table.Column<string>(type: "jsonb", nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    maturity_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_monetisation_records", x => x.monetisation_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_monitoring_events",
                columns: table => new
                {
                    event_id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    event_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    description = table.Column<string>(type: "text", nullable: true),
                    event_data = table.Column<string>(type: "jsonb", nullable: true),
                    metric_values = table.Column<string>(type: "jsonb", nullable: true),
                    threshold_breached = table.Column<string>(type: "jsonb", nullable: true),
                    thresholds_breached = table.Column<string>(type: "jsonb", nullable: true),
                    auto_action_taken = table.Column<string>(type: "text", nullable: true),
                    auto_action_executed = table.Column<bool>(type: "boolean", nullable: false),
                    auto_actions_taken = table.Column<string>(type: "jsonb", nullable: true),
                    escalation_level = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    requires_escalation = table.Column<bool>(type: "boolean", nullable: false),
                    escalated_to = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    correlation_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    resolved = table.Column<bool>(type: "boolean", nullable: false),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_detail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    detected_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_monitoring_events", x => x.event_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_reporting_subscriptions",
                columns: table => new
                {
                    subscription_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    subscription_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    report_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    schedule = table.Column<string>(type: "text", nullable: true),
                    webhook_url = table.Column<string>(type: "text", nullable: true),
                    configuration = table.Column<string>(type: "jsonb", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    subscribed_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_reporting_subscriptions", x => x.subscription_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_risk_scores",
                columns: table => new
                {
                    score_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    overall_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    risk_tier = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    volatility_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    liquidity_depth_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    settlement_reliability_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    redemption_pressure_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    anomaly_signal_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    jurisdiction_risk_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    compliance_flag_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    issuer_health_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    scoring_inputs = table.Column<string>(type: "jsonb", nullable: true),
                    factor_weights = table.Column<string>(type: "jsonb", nullable: true),
                    triggered_controls = table.Column<string>(type: "jsonb", nullable: true),
                    triggered_action = table.Column<string>(type: "text", nullable: true),
                    score_change = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    previous_tier = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    previous_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    evaluated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    evidence_hash = table.Column<string>(type: "text", nullable: true),
                    evaluated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    computed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_risk_scores", x => x.score_id);
                });

            migrationBuilder.CreateTable(
                name: "asset_tokenisation_records",
                columns: table => new
                {
                    tokenisation_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    source_asset_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    tokenisation_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    tokenisation_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    legal_authority = table.Column<string>(type: "jsonb", nullable: true),
                    legal_authority_proof = table.Column<string>(type: "jsonb", nullable: true),
                    custody_proof = table.Column<string>(type: "jsonb", nullable: true),
                    reserve_proof = table.Column<string>(type: "jsonb", nullable: true),
                    issuance_rules = table.Column<string>(type: "jsonb", nullable: true),
                    redemption_rules = table.Column<string>(type: "jsonb", nullable: true),
                    underlying_asset_ref = table.Column<string>(type: "text", nullable: true),
                    token_contract_address = table.Column<string>(type: "text", nullable: true),
                    mint_transaction_hash = table.Column<string>(type: "text", nullable: true),
                    tokenised_amount = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    validation_results = table.Column<string>(type: "jsonb", nullable: true),
                    actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    initiated_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    approvals = table.Column<string>(type: "jsonb", nullable: true),
                    evidence_hash = table.Column<string>(type: "text", nullable: true),
                    tokenised_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_tokenisation_records", x => x.tokenisation_id);
                });

            migrationBuilder.CreateTable(
                name: "assets",
                columns: table => new
                {
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    symbol = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    asset_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_class = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    issuer_entity_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    lifecycle_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    jurisdictions = table.Column<string>(type: "jsonb", nullable: true),
                    custody_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    issuance_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    redemption_model = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    supply_policy = table.Column<string>(type: "jsonb", nullable: true),
                    transfer_rules = table.Column<string>(type: "jsonb", nullable: true),
                    risk_declaration = table.Column<string>(type: "jsonb", nullable: true),
                    legal_documentation = table.Column<string>(type: "jsonb", nullable: true),
                    reserve_proof = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_disclosures = table.Column<string>(type: "jsonb", nullable: true),
                    requested_capabilities = table.Column<string>(type: "jsonb", nullable: true),
                    target_platforms = table.Column<string>(type: "jsonb", nullable: true),
                    total_supply = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    circulating_supply = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    frozen_supply = table.Column<decimal>(type: "numeric(38,18)", nullable: false),
                    denomination_currency = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    is_transferable = table.Column<bool>(type: "boolean", nullable: false),
                    is_mintable = table.Column<bool>(type: "boolean", nullable: false),
                    is_burnable = table.Column<bool>(type: "boolean", nullable: false),
                    is_freezable = table.Column<bool>(type: "boolean", nullable: false),
                    capability_contract_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    liquidity_profile_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    current_risk_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    current_risk_tier = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    metadata = table.Column<string>(type: "jsonb", nullable: true),
                    created_by = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    dissolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_assets", x => x.asset_id);
                });

            migrationBuilder.CreateTable(
                name: "bank_applications",
                columns: table => new
                {
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    InstitutionType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    SwiftBic = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    LegalEntityIdentifier = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    RegistrationNumber = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    JurisdictionCountry = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: true),
                    HeadquartersAddress = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Website = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    RailsCapabilities = table.Column<string>(type: "jsonb", nullable: true),
                    ContactMatrix = table.Column<string>(type: "jsonb", nullable: true),
                    ComplianceStack = table.Column<string>(type: "jsonb", nullable: true),
                    IpRanges = table.Column<string>(type: "jsonb", nullable: true),
                    RequestedModules = table.Column<string>(type: "jsonb", nullable: true),
                    Documents = table.Column<string>(type: "jsonb", nullable: true),
                    RiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false, defaultValue: "draft"),
                    ValidationResult = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ValidationDetails = table.Column<string>(type: "jsonb", nullable: true),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    SubmittedByEmail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ReviewedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ReviewNotes = table.Column<string>(type: "character varying(2048)", maxLength: 2048, nullable: true),
                    TrackingUrl = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ReviewedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_applications", x => x.ApplicationId);
                });

            migrationBuilder.CreateTable(
                name: "compliance_policies",
                columns: table => new
                {
                    PolicyId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Framework = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ControlId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ControlName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Description = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Evidence = table.Column<string>(type: "jsonb", nullable: true),
                    MappedControls = table.Column<string>(type: "jsonb", nullable: true),
                    Assessor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    LastAssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    NextAssessmentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_compliance_policies", x => x.PolicyId);
                });

            migrationBuilder.CreateTable(
                name: "config_map_entries",
                columns: table => new
                {
                    EntryId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ConfigType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ConfigKey = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ConfigValue = table.Column<string>(type: "jsonb", nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "active"),
                    ModifiedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ChangeReason = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    PreviousValue = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_config_map_entries", x => x.EntryId);
                });

            migrationBuilder.CreateTable(
                name: "country_application_audit_events",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    event_type = table.Column<string>(type: "text", nullable: true),
                    actor = table.Column<string>(type: "text", nullable: true),
                    event_data = table.Column<string>(type: "text", nullable: true),
                    ip_address = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_country_application_audit_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "country_application_documents",
                columns: table => new
                {
                    document_id = table.Column<string>(type: "text", nullable: false),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    file_name = table.Column<string>(type: "text", nullable: true),
                    content_type = table.Column<string>(type: "text", nullable: true),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    file_hash = table.Column<string>(type: "text", nullable: true),
                    blob_storage_path = table.Column<string>(type: "text", nullable: true),
                    scan_status = table.Column<string>(type: "text", nullable: true),
                    document_type = table.Column<string>(type: "text", nullable: true),
                    is_encrypted = table.Column<bool>(type: "boolean", nullable: false),
                    legal_hold = table.Column<bool>(type: "boolean", nullable: false),
                    retention_days = table.Column<int>(type: "integer", nullable: false),
                    uploaded_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_country_application_documents", x => x.document_id);
                });

            migrationBuilder.CreateTable(
                name: "country_application_state_transitions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    from_state = table.Column<string>(type: "text", nullable: true),
                    to_state = table.Column<string>(type: "text", nullable: true),
                    triggered_by = table.Column<string>(type: "text", nullable: true),
                    reason = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    transitioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_country_application_state_transitions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "country_applications",
                columns: table => new
                {
                    application_id = table.Column<string>(type: "text", nullable: false),
                    legal_name = table.Column<string>(type: "text", nullable: true),
                    short_name = table.Column<string>(type: "text", nullable: true),
                    jurisdiction = table.Column<string>(type: "text", nullable: true),
                    capital = table.Column<string>(type: "text", nullable: true),
                    official_gov_domain = table.Column<string>(type: "text", nullable: true),
                    official_finance_domain = table.Column<string>(type: "text", nullable: true),
                    central_bank_domain = table.Column<string>(type: "text", nullable: true),
                    contact_ops_email = table.Column<string>(type: "text", nullable: true),
                    contact_treasury_ops_email = table.Column<string>(type: "text", nullable: true),
                    contact_escalation_email = table.Column<string>(type: "text", nullable: true),
                    contact_management_email = table.Column<string>(type: "text", nullable: true),
                    requested_capabilities = table.Column<string>(type: "text", nullable: true),
                    ip_ranges = table.Column<string>(type: "text", nullable: true),
                    documents_json = table.Column<string>(type: "text", nullable: true),
                    certificates_json = table.Column<string>(type: "text", nullable: true),
                    ministry_list = table.Column<string>(type: "text", nullable: true),
                    constitutional_model = table.Column<string>(type: "text", nullable: true),
                    elections_authority = table.Column<string>(type: "text", nullable: true),
                    risk_score = table.Column<int>(type: "integer", nullable: false),
                    validation_status = table.Column<string>(type: "text", nullable: true),
                    state = table.Column<string>(type: "text", nullable: true),
                    tracking_token = table.Column<string>(type: "text", nullable: true),
                    submitted_by_email = table.Column<string>(type: "text", nullable: true),
                    submitted_by_name = table.Column<string>(type: "text", nullable: true),
                    submitted_by_ip = table.Column<string>(type: "text", nullable: true),
                    reviewer_id = table.Column<string>(type: "text", nullable: true),
                    reviewer_team = table.Column<string>(type: "text", nullable: true),
                    review_notes = table.Column<string>(type: "text", nullable: true),
                    rejection_reason = table.Column<string>(type: "text", nullable: true),
                    idempotency_key = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    validated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_country_applications", x => x.application_id);
                });

            migrationBuilder.CreateTable(
                name: "credential_lifecycle_entries",
                columns: table => new
                {
                    EntryId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CredentialId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Action = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Reason = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    PreviousStatus = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    NewStatus = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ScheduledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    NextRotationAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    InitiatedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_credential_lifecycle_entries", x => x.EntryId);
                });

            migrationBuilder.CreateTable(
                name: "entities",
                columns: table => new
                {
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EntityClass = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Tier = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    PrimaryDomain = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    AdminDomain = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ApiCredentials = table.Column<string>(type: "jsonb", nullable: true),
                    SigningKeys = table.Column<string>(type: "jsonb", nullable: true),
                    AllowedScopes = table.Column<string>(type: "jsonb", nullable: true),
                    RateLimits = table.Column<string>(type: "jsonb", nullable: true),
                    IpAllowlist = table.Column<string>(type: "jsonb", nullable: true),
                    PermissionTemplate = table.Column<string>(type: "jsonb", nullable: true),
                    Contacts = table.Column<string>(type: "jsonb", nullable: true),
                    EnabledModules = table.Column<string>(type: "jsonb", nullable: true),
                    IntegrationConfig = table.Column<string>(type: "jsonb", nullable: true),
                    CompliancePosture = table.Column<string>(type: "jsonb", nullable: true),
                    SlaRules = table.Column<string>(type: "jsonb", nullable: true),
                    RoutingLogic = table.Column<string>(type: "jsonb", nullable: true),
                    AutomationTriggers = table.Column<string>(type: "jsonb", nullable: true),
                    MonitoringThresholds = table.Column<string>(type: "jsonb", nullable: true),
                    ApprovalRequirements = table.Column<string>(type: "jsonb", nullable: true),
                    RiskModel = table.Column<string>(type: "jsonb", nullable: true),
                    MaturityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DirectoryListed = table.Column<bool>(type: "boolean", nullable: false),
                    ConfigVersion = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspendedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DeactivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entities", x => x.EntityId);
                });

            migrationBuilder.CreateTable(
                name: "entity_applications",
                columns: table => new
                {
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EntityClass = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RegulatoryStatus = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Licenses = table.Column<string>(type: "jsonb", nullable: true),
                    ServicesProvided = table.Column<string>(type: "jsonb", nullable: true),
                    IntegrationsRequired = table.Column<string>(type: "jsonb", nullable: true),
                    IpRanges = table.Column<string>(type: "jsonb", nullable: true),
                    Contacts = table.Column<string>(type: "jsonb", nullable: true),
                    TechnicalCapabilities = table.Column<string>(type: "jsonb", nullable: true),
                    SecurityModel = table.Column<string>(type: "jsonb", nullable: true),
                    CompliancePosture = table.Column<string>(type: "jsonb", nullable: true),
                    RequestedPermissions = table.Column<string>(type: "jsonb", nullable: true),
                    Documents = table.Column<string>(type: "jsonb", nullable: true),
                    RiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ValidationState = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ValidationDetails = table.Column<string>(type: "jsonb", nullable: true),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    SubmittedByEmail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ReviewedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ReviewNotes = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    Website = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    DomainName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    HeadquartersAddress = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    JurisdictionCountry = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    RegistrationNumber = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ReviewedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_applications", x => x.ApplicationId);
                });

            migrationBuilder.CreateTable(
                name: "entity_audit_trail",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CorrelationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsImmutable = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RetentionExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_audit_trail", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "entity_metrics_snapshots",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    IntegrationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    LatencyMs = table.Column<decimal>(type: "numeric(10,2)", nullable: false),
                    ErrorRate = table.Column<decimal>(type: "numeric(5,4)", nullable: false),
                    ThroughputRpm = table.Column<long>(type: "bigint", nullable: false),
                    RetryCount = table.Column<long>(type: "bigint", nullable: false),
                    HealthStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    DetailedMetrics = table.Column<string>(type: "jsonb", nullable: true),
                    AnomalyDetection = table.Column<string>(type: "jsonb", nullable: true),
                    RecordedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_metrics_snapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "entity_security_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    SourceIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ActionTaken = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    CorrelationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsImmutable = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RetentionExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_security_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "governance_audit_logs",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Category = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ResourceType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ResourceId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    PreviousState = table.Column<string>(type: "jsonb", nullable: true),
                    NewState = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Immutable = table.Column<bool>(type: "boolean", nullable: false),
                    RetentionDays = table.Column<int>(type: "integer", nullable: false),
                    IntegrityHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PreviousHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RetainUntil = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_governance_audit_logs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "kingdom_application_audit_events",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    event_type = table.Column<string>(type: "text", nullable: true),
                    actor = table.Column<string>(type: "text", nullable: true),
                    actor_chain = table.Column<string>(type: "text", nullable: true),
                    event_data = table.Column<string>(type: "text", nullable: true),
                    ip_address = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_kingdom_application_audit_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "kingdom_application_documents",
                columns: table => new
                {
                    document_id = table.Column<string>(type: "text", nullable: false),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    file_name = table.Column<string>(type: "text", nullable: true),
                    content_type = table.Column<string>(type: "text", nullable: true),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    file_hash = table.Column<string>(type: "text", nullable: true),
                    blob_storage_path = table.Column<string>(type: "text", nullable: true),
                    scan_status = table.Column<string>(type: "text", nullable: true),
                    document_type = table.Column<string>(type: "text", nullable: true),
                    is_encrypted = table.Column<bool>(type: "boolean", nullable: false),
                    legal_hold = table.Column<bool>(type: "boolean", nullable: false),
                    retention_days = table.Column<int>(type: "integer", nullable: false),
                    uploaded_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_kingdom_application_documents", x => x.document_id);
                });

            migrationBuilder.CreateTable(
                name: "kingdom_application_state_transitions",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    from_state = table.Column<string>(type: "text", nullable: true),
                    to_state = table.Column<string>(type: "text", nullable: true),
                    triggered_by = table.Column<string>(type: "text", nullable: true),
                    approval_chain = table.Column<string>(type: "text", nullable: true),
                    reason = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    transitioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_kingdom_application_state_transitions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "kingdom_applications",
                columns: table => new
                {
                    application_id = table.Column<string>(type: "text", nullable: false),
                    legal_name = table.Column<string>(type: "text", nullable: true),
                    short_name = table.Column<string>(type: "text", nullable: true),
                    jurisdiction = table.Column<string>(type: "text", nullable: true),
                    capital = table.Column<string>(type: "text", nullable: true),
                    official_gov_domain = table.Column<string>(type: "text", nullable: true),
                    official_finance_domain = table.Column<string>(type: "text", nullable: true),
                    central_bank_domain = table.Column<string>(type: "text", nullable: true),
                    contact_ops_email = table.Column<string>(type: "text", nullable: true),
                    contact_treasury_ops_email = table.Column<string>(type: "text", nullable: true),
                    contact_escalation_email = table.Column<string>(type: "text", nullable: true),
                    contact_management_email = table.Column<string>(type: "text", nullable: true),
                    requested_capabilities = table.Column<string>(type: "text", nullable: true),
                    ip_ranges = table.Column<string>(type: "text", nullable: true),
                    documents_json = table.Column<string>(type: "text", nullable: true),
                    certificates_json = table.Column<string>(type: "text", nullable: true),
                    monarchy_type = table.Column<string>(type: "text", nullable: true),
                    royal_offices = table.Column<string>(type: "text", nullable: true),
                    royal_signing_authority = table.Column<string>(type: "text", nullable: true),
                    royal_treasury_contact = table.Column<string>(type: "text", nullable: true),
                    court_ops_contact = table.Column<string>(type: "text", nullable: true),
                    royal_audit_contact = table.Column<string>(type: "text", nullable: true),
                    dual_control_required = table.Column<bool>(type: "boolean", nullable: false),
                    royal_ca_required = table.Column<bool>(type: "boolean", nullable: false),
                    risk_score = table.Column<int>(type: "integer", nullable: false),
                    validation_status = table.Column<string>(type: "text", nullable: true),
                    state = table.Column<string>(type: "text", nullable: true),
                    tracking_token = table.Column<string>(type: "text", nullable: true),
                    submitted_by_email = table.Column<string>(type: "text", nullable: true),
                    submitted_by_name = table.Column<string>(type: "text", nullable: true),
                    submitted_by_ip = table.Column<string>(type: "text", nullable: true),
                    reviewer_id = table.Column<string>(type: "text", nullable: true),
                    reviewer_team = table.Column<string>(type: "text", nullable: true),
                    review_notes = table.Column<string>(type: "text", nullable: true),
                    rejection_reason = table.Column<string>(type: "text", nullable: true),
                    gov_approval_status = table.Column<string>(type: "text", nullable: true),
                    royal_approval_status = table.Column<string>(type: "text", nullable: true),
                    gov_approver_id = table.Column<string>(type: "text", nullable: true),
                    royal_approver_id = table.Column<string>(type: "text", nullable: true),
                    idempotency_key = table.Column<string>(type: "text", nullable: true),
                    audit_hash = table.Column<string>(type: "text", nullable: true),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    validated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    gov_approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    royal_approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_kingdom_applications", x => x.application_id);
                });

            migrationBuilder.CreateTable(
                name: "module_registrations",
                columns: table => new
                {
                    ModuleId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ModuleName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ModuleType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Version = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "registered"),
                    Configuration = table.Column<string>(type: "jsonb", nullable: true),
                    Metrics = table.Column<string>(type: "jsonb", nullable: true),
                    HealthStatus = table.Column<string>(type: "jsonb", nullable: true),
                    Endpoint = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    RegisteredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastHeartbeatAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_module_registrations", x => x.ModuleId);
                });

            migrationBuilder.CreateTable(
                name: "nation_compliance_evidence",
                columns: table => new
                {
                    evidence_id = table.Column<string>(type: "text", nullable: false),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    policy_pack = table.Column<string>(type: "text", nullable: true),
                    evidence_type = table.Column<string>(type: "text", nullable: true),
                    who = table.Column<string>(type: "text", nullable: true),
                    what = table.Column<string>(type: "text", nullable: true),
                    why = table.Column<string>(type: "text", nullable: true),
                    approval_chain = table.Column<string>(type: "text", nullable: true),
                    evidence_data = table.Column<string>(type: "text", nullable: true),
                    is_compliant = table.Column<bool>(type: "boolean", nullable: false),
                    generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_compliance_evidence", x => x.evidence_id);
                });

            migrationBuilder.CreateTable(
                name: "nation_report_subscriptions",
                columns: table => new
                {
                    subscription_id = table.Column<string>(type: "text", nullable: false),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    report_type = table.Column<string>(type: "text", nullable: true),
                    delivery_method = table.Column<string>(type: "text", nullable: true),
                    schedule_cron = table.Column<string>(type: "text", nullable: true),
                    recipients = table.Column<string>(type: "text", nullable: true),
                    threshold_config = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_report_subscriptions", x => x.subscription_id);
                });

            migrationBuilder.CreateTable(
                name: "nation_sovereign_audit_log",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    entity_type = table.Column<string>(type: "text", nullable: true),
                    action = table.Column<string>(type: "text", nullable: true),
                    actor = table.Column<string>(type: "text", nullable: true),
                    actor_chain = table.Column<string>(type: "text", nullable: true),
                    resource = table.Column<string>(type: "text", nullable: true),
                    detail = table.Column<string>(type: "text", nullable: true),
                    ip_address = table.Column<string>(type: "text", nullable: true),
                    device_posture = table.Column<string>(type: "text", nullable: true),
                    geo_location = table.Column<string>(type: "text", nullable: true),
                    risk_level = table.Column<string>(type: "text", nullable: true),
                    policy_check_result = table.Column<string>(type: "text", nullable: true),
                    evidence_hash = table.Column<string>(type: "text", nullable: true),
                    is_reversible = table.Column<bool>(type: "boolean", nullable: false),
                    reversed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    retention_expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    occurred_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_sovereign_audit_log", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "nation_tenant_credentials",
                columns: table => new
                {
                    credential_id = table.Column<string>(type: "text", nullable: false),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    credential_type = table.Column<string>(type: "text", nullable: true),
                    credential_purpose = table.Column<string>(type: "text", nullable: true),
                    trust_root = table.Column<string>(type: "text", nullable: true),
                    issued_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    revoked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_tenant_credentials", x => x.credential_id);
                });

            migrationBuilder.CreateTable(
                name: "nation_tenant_modules",
                columns: table => new
                {
                    module_id = table.Column<string>(type: "text", nullable: false),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    module_name = table.Column<string>(type: "text", nullable: true),
                    module_version = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "text", nullable: true),
                    kill_switch_active = table.Column<bool>(type: "boolean", nullable: false),
                    metrics_endpoint = table.Column<string>(type: "text", nullable: true),
                    config_json = table.Column<string>(type: "text", nullable: true),
                    enabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    disabled_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_tenant_modules", x => x.module_id);
                });

            migrationBuilder.CreateTable(
                name: "nation_tenant_roles",
                columns: table => new
                {
                    role_id = table.Column<string>(type: "text", nullable: false),
                    tenant_id = table.Column<string>(type: "text", nullable: true),
                    role_name = table.Column<string>(type: "text", nullable: true),
                    role_category = table.Column<string>(type: "text", nullable: true),
                    permissions = table.Column<string>(type: "text", nullable: true),
                    requires_dual_control = table.Column<bool>(type: "boolean", nullable: false),
                    approval_chain = table.Column<string>(type: "text", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_tenant_roles", x => x.role_id);
                });

            migrationBuilder.CreateTable(
                name: "nation_tenants",
                columns: table => new
                {
                    tenant_id = table.Column<string>(type: "text", nullable: false),
                    application_id = table.Column<string>(type: "text", nullable: true),
                    entity_type = table.Column<string>(type: "text", nullable: true),
                    legal_name = table.Column<string>(type: "text", nullable: true),
                    short_name = table.Column<string>(type: "text", nullable: true),
                    portal_domain = table.Column<string>(type: "text", nullable: true),
                    admin_portal_domain = table.Column<string>(type: "text", nullable: true),
                    onboarding_site_url = table.Column<string>(type: "text", nullable: true),
                    user_onboarding_site_url = table.Column<string>(type: "text", nullable: true),
                    rbac_template = table.Column<string>(type: "text", nullable: true),
                    enabled_modules = table.Column<string>(type: "text", nullable: true),
                    ip_allowlist = table.Column<string>(type: "text", nullable: true),
                    jwt_validity_days = table.Column<int>(type: "integer", nullable: false),
                    mtls_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    dual_trust_roots = table.Column<bool>(type: "boolean", nullable: false),
                    dual_control_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    status = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deactivated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_tenants", x => x.tenant_id);
                });

            migrationBuilder.CreateTable(
                name: "onboarding_approvals",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    case_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    approval_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    approver = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    approver_role = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    approval_chain = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    decision = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    conditions = table.Column<string>(type: "text", nullable: true),
                    evidence_ref = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    decided_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_onboarding_approvals", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "onboarding_artifacts",
                columns: table => new
                {
                    artifact_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    case_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    artifact_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    file_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    content_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    file_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    blob_storage_path = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    content_json = table.Column<string>(type: "text", nullable: true),
                    is_encrypted = table.Column<bool>(type: "boolean", nullable: false),
                    is_signed = table.Column<bool>(type: "boolean", nullable: false),
                    signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    retention_days = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_onboarding_artifacts", x => x.artifact_id);
                });

            migrationBuilder.CreateTable(
                name: "onboarding_cases",
                columns: table => new
                {
                    case_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    entity_type = table.Column<int>(type: "integer", nullable: false),
                    target_platforms = table.Column<string>(type: "text", nullable: false),
                    state = table.Column<int>(type: "integer", nullable: false),
                    risk_score = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    risk_tier = table.Column<int>(type: "integer", nullable: false),
                    submitted_payload_ref = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    negotiated_capabilities_ref = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    capability_contract_ref = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    entity_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    entity_class = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    jurisdiction_country = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    registration_number = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    domain_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    website = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    contact_email = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    payload_json = table.Column<string>(type: "text", nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    owner = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    reviewers = table.Column<string>(type: "text", nullable: true),
                    idempotency_key = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    payload_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    source_ip = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    submitted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    approved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    rolled_back_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_onboarding_cases", x => x.case_id);
                });

            migrationBuilder.CreateTable(
                name: "onboarding_state_events",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    case_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    from_state = table.Column<int>(type: "integer", nullable: false),
                    to_state = table.Column<int>(type: "integer", nullable: false),
                    reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: false),
                    actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    actor_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ip_address = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    metadata_json = table.Column<string>(type: "text", nullable: true),
                    transitioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_onboarding_state_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "onboarding_tasks",
                columns: table => new
                {
                    task_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    case_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    step_name = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    step_order = table.Column<int>(type: "integer", nullable: false),
                    status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    retry_count = table.Column<int>(type: "integer", nullable: false),
                    max_retries = table.Column<int>(type: "integer", nullable: false),
                    is_compensatable = table.Column<bool>(type: "boolean", nullable: false),
                    compensation_status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    input_json = table.Column<string>(type: "text", nullable: true),
                    output_json = table.Column<string>(type: "text", nullable: true),
                    error_json = table.Column<string>(type: "text", nullable: true),
                    depends_on = table.Column<string>(type: "text", nullable: true),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_onboarding_tasks", x => x.task_id);
                });

            migrationBuilder.CreateTable(
                name: "optimization_recommendations",
                columns: table => new
                {
                    RecommendationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Category = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Title = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Description = table.Column<string>(type: "text", nullable: true),
                    Impact = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Effort = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Metrics = table.Column<string>(type: "jsonb", nullable: true),
                    CongestionForecast = table.Column<string>(type: "jsonb", nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Priority = table.Column<int>(type: "integer", nullable: false),
                    DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_optimization_recommendations", x => x.RecommendationId);
                });

            migrationBuilder.CreateTable(
                name: "orchestration_events",
                columns: table => new
                {
                    EventId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    WorkflowType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    WorkflowId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    StepName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Input = table.Column<string>(type: "jsonb", nullable: true),
                    Output = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_orchestration_events", x => x.EventId);
                });

            migrationBuilder.CreateTable(
                name: "partner_applications",
                columns: table => new
                {
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OrganizationName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    IntegrationType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TargetPlatforms = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformCapabilities = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformPermissions = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformIntegrations = table.Column<string>(type: "jsonb", nullable: true),
                    TechnicalCapabilities = table.Column<string>(type: "jsonb", nullable: true),
                    ApisOffered = table.Column<string>(type: "jsonb", nullable: true),
                    SupportedProtocols = table.Column<string>(type: "jsonb", nullable: true),
                    SecurityModel = table.Column<string>(type: "jsonb", nullable: true),
                    IpRanges = table.Column<string>(type: "jsonb", nullable: true),
                    ContactMatrix = table.Column<string>(type: "jsonb", nullable: true),
                    CompliancePosture = table.Column<string>(type: "jsonb", nullable: true),
                    RequestedPermissions = table.Column<string>(type: "jsonb", nullable: true),
                    Documents = table.Column<string>(type: "jsonb", nullable: true),
                    RiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ValidationState = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ValidationDetails = table.Column<string>(type: "jsonb", nullable: true),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    SubmittedByEmail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SubmittedByIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ReviewedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ReviewNotes = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    Website = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    DomainName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    HeadquartersAddress = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    JurisdictionCountry = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    RegistrationNumber = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    SubmittedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ReviewedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_applications", x => x.ApplicationId);
                });

            migrationBuilder.CreateTable(
                name: "partner_audit_trail",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    UserAgent = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CorrelationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsImmutable = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RetentionExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_audit_trail", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "partner_metrics_snapshots",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    IntegrationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Platform = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    ApiLatencyMs = table.Column<decimal>(type: "numeric(10,2)", nullable: false),
                    ErrorRate = table.Column<decimal>(type: "numeric(5,4)", nullable: false),
                    ThroughputRpm = table.Column<long>(type: "bigint", nullable: false),
                    RetryCount = table.Column<long>(type: "bigint", nullable: false),
                    HealthStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    DetailedMetrics = table.Column<string>(type: "jsonb", nullable: true),
                    RecordedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_metrics_snapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "partner_sync_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    IntegrationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SyncType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Direction = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    RecordsProcessed = table.Column<long>(type: "bigint", nullable: false),
                    RecordsFailed = table.Column<long>(type: "bigint", nullable: false),
                    ErrorDetails = table.Column<string>(type: "jsonb", nullable: true),
                    DriftReport = table.Column<string>(type: "jsonb", nullable: true),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_sync_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "partners",
                columns: table => new
                {
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OrganizationName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    IntegrationType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Tier = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    TargetPlatforms = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformCapabilities = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformPermissions = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformIntegrations = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformEndpoints = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformRateLimits = table.Column<string>(type: "jsonb", nullable: true),
                    ApiCredentials = table.Column<string>(type: "jsonb", nullable: true),
                    WebhookEndpoints = table.Column<string>(type: "jsonb", nullable: true),
                    SigningKeys = table.Column<string>(type: "jsonb", nullable: true),
                    AllowedScopes = table.Column<string>(type: "jsonb", nullable: true),
                    RateLimits = table.Column<string>(type: "jsonb", nullable: true),
                    IpAllowlist = table.Column<string>(type: "jsonb", nullable: true),
                    EndpointRestrictions = table.Column<string>(type: "jsonb", nullable: true),
                    PermissionTiers = table.Column<string>(type: "jsonb", nullable: true),
                    ContactMatrix = table.Column<string>(type: "jsonb", nullable: true),
                    EnabledModules = table.Column<string>(type: "jsonb", nullable: true),
                    IntegrationConfig = table.Column<string>(type: "jsonb", nullable: true),
                    CompliancePosture = table.Column<string>(type: "jsonb", nullable: true),
                    MaturityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    MaturityDetails = table.Column<string>(type: "jsonb", nullable: true),
                    RiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskScoreKoreNet = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskScoreKoreNation = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskDetails = table.Column<string>(type: "jsonb", nullable: true),
                    SandboxEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    SandboxEndpoint = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SuspendedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    DeactivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partners", x => x.PartnerId);
                });

            migrationBuilder.CreateTable(
                name: "platform_audit_trail",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    PreviousState = table.Column<string>(type: "jsonb", nullable: true),
                    NewState = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_platform_audit_trail", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "playbook_audit_entries",
                columns: table => new
                {
                    AuditId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    DocumentSlug = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Action = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ActorId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ActorType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    ContentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Details = table.Column<string>(type: "jsonb", nullable: true),
                    Timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_playbook_audit_entries", x => x.AuditId);
                });

            migrationBuilder.CreateTable(
                name: "playbook_documents",
                columns: table => new
                {
                    DocumentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Slug = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Title = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Content = table.Column<string>(type: "text", nullable: false),
                    ContentHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Category = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Tags = table.Column<string>(type: "jsonb", nullable: true),
                    ChangeReason = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    ModifiedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    LastSyncedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_playbook_documents", x => x.DocumentId);
                });

            migrationBuilder.CreateTable(
                name: "rail_maturity_scores",
                columns: table => new
                {
                    ScoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RailId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OverallScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ConnectivityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RealTimeCapabilityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    SecurityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    SyncReliabilityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ObservabilityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    AutomationScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ResilienceScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DimensionDetails = table.Column<string>(type: "jsonb", nullable: true),
                    Roadmap = table.Column<string>(type: "jsonb", nullable: true),
                    QuickWins = table.Column<string>(type: "jsonb", nullable: true),
                    MediumUpgrades = table.Column<string>(type: "jsonb", nullable: true),
                    ArchitectureUpgrades = table.Column<string>(type: "jsonb", nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    ScoredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_rail_maturity_scores", x => x.ScoreId);
                });

            migrationBuilder.CreateTable(
                name: "rail_provisions",
                columns: table => new
                {
                    RailId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RailType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RailName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "provisioning"),
                    ConnectionConfig = table.Column<string>(type: "jsonb", nullable: true),
                    Capabilities = table.Column<string>(type: "jsonb", nullable: true),
                    UipPropagation = table.Column<bool>(type: "boolean", nullable: false),
                    UetrPropagation = table.Column<bool>(type: "boolean", nullable: false),
                    UniversalLedgerMapping = table.Column<bool>(type: "boolean", nullable: false),
                    RealTimeSync = table.Column<bool>(type: "boolean", nullable: false),
                    BackfillSync = table.Column<bool>(type: "boolean", nullable: false),
                    Reconciliation = table.Column<bool>(type: "boolean", nullable: false),
                    DriftDetection = table.Column<bool>(type: "boolean", nullable: false),
                    Replay = table.Column<bool>(type: "boolean", nullable: false),
                    Idempotency = table.Column<bool>(type: "boolean", nullable: false),
                    SyncState = table.Column<string>(type: "jsonb", nullable: true),
                    LastSyncStatus = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    LastSyncAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_rail_provisions", x => x.RailId);
                });

            migrationBuilder.CreateTable(
                name: "reliability_events",
                columns: table => new
                {
                    EventId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ServiceName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ReplayData = table.Column<string>(type: "jsonb", nullable: true),
                    CorrelationId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    IdempotencyKey = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    IsReplayed = table.Column<bool>(type: "boolean", nullable: false),
                    ReplayCount = table.Column<int>(type: "integer", nullable: false),
                    FailoverTarget = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReplayedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_reliability_events", x => x.EventId);
                });

            migrationBuilder.CreateTable(
                name: "report_artifacts",
                columns: table => new
                {
                    ArtifactId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SubscriptionId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ReportName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    OutputFormat = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    StoragePath = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    FileSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "generated"),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_report_artifacts", x => x.ArtifactId);
                });

            migrationBuilder.CreateTable(
                name: "report_subscriptions",
                columns: table => new
                {
                    SubscriptionId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ReportName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ReportType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Schedule = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Recipients = table.Column<string>(type: "jsonb", nullable: true),
                    Filters = table.Column<string>(type: "jsonb", nullable: true),
                    Parameters = table.Column<string>(type: "jsonb", nullable: true),
                    OutputFormat = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "active"),
                    LastGeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    NextScheduledAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_report_subscriptions", x => x.SubscriptionId);
                });

            migrationBuilder.CreateTable(
                name: "risk_assessments",
                columns: table => new
                {
                    AssessmentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SubjectType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SubjectId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    OverallRiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    JurisdictionScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    BehaviorScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    AnomalyScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DocumentScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    IpReputationScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Decision = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Factors = table.Column<string>(type: "jsonb", nullable: true),
                    Recommendations = table.Column<string>(type: "jsonb", nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    AssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_risk_assessments", x => x.AssessmentId);
                });

            migrationBuilder.CreateTable(
                name: "security_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ActorId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    SourceIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    DeviceFingerprint = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    GeoLocation = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    Resolution = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_security_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_chat_conversations",
                columns: table => new
                {
                    ConversationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    UserId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Persona = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "active"),
                    AssignedTo = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Priority = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    IsEscalated = table.Column<bool>(type: "boolean", nullable: false),
                    EscalatedTo = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Subject = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Tags = table.Column<string>(type: "jsonb", nullable: true),
                    RbacContext = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ClosedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_chat_conversations", x => x.ConversationId);
                });

            migrationBuilder.CreateTable(
                name: "sentinel_chat_messages",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ConversationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SenderId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    SenderType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Content = table.Column<string>(type: "text", nullable: false),
                    Attachments = table.Column<string>(type: "jsonb", nullable: true),
                    Metadata = table.Column<string>(type: "jsonb", nullable: true),
                    SentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ReadAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sentinel_chat_messages", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "settlement_configurations",
                columns: table => new
                {
                    ConfigId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    RailId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    SettlementWindows = table.Column<string>(type: "jsonb", nullable: true),
                    CutoffTimes = table.Column<string>(type: "jsonb", nullable: true),
                    CurrencyMappings = table.Column<string>(type: "jsonb", nullable: true),
                    CounterpartyMappings = table.Column<string>(type: "jsonb", nullable: true),
                    RoutingLogic = table.Column<string>(type: "jsonb", nullable: true),
                    CapabilityFlags = table.Column<string>(type: "jsonb", nullable: true),
                    DefaultCurrency = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    SettlementMode = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "active"),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_settlement_configurations", x => x.ConfigId);
                });

            migrationBuilder.CreateTable(
                name: "sre_metrics_snapshots",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ServiceName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    MetricName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Value = table.Column<decimal>(type: "numeric(18,6)", nullable: false),
                    Labels = table.Column<string>(type: "jsonb", nullable: true),
                    RecordedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sre_metrics_snapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "sre_slo_definitions",
                columns: table => new
                {
                    SloId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ServiceName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    MetricName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TargetValue = table.Column<decimal>(type: "numeric(10,4)", nullable: false),
                    TargetUnit = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    CurrentValue = table.Column<decimal>(type: "numeric(10,4)", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "healthy"),
                    AlertConfig = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorBudget = table.Column<string>(type: "jsonb", nullable: true),
                    WindowDays = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sre_slo_definitions", x => x.SloId);
                });

            migrationBuilder.CreateTable(
                name: "tenant_credentials",
                columns: table => new
                {
                    CredentialId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CredentialType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    AdminEmail = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    AdminName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    JwtConfig = table.Column<string>(type: "jsonb", nullable: true),
                    MtlsCertificateInfo = table.Column<string>(type: "jsonb", nullable: true),
                    LickSignatureConfig = table.Column<string>(type: "jsonb", nullable: true),
                    MfaEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    DeviceTrustEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    IpAllowlist = table.Column<string>(type: "jsonb", nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "active"),
                    IssuedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_tenant_credentials", x => x.CredentialId);
                });

            migrationBuilder.CreateTable(
                name: "tenant_provisions",
                columns: table => new
                {
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    BankSlug = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PrimaryDomain = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    AdminDomain = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "pending"),
                    DirectoryListing = table.Column<string>(type: "jsonb", nullable: true),
                    OnboardingPortals = table.Column<string>(type: "jsonb", nullable: true),
                    DnsRecords = table.Column<string>(type: "jsonb", nullable: true),
                    TlsCertificates = table.Column<string>(type: "jsonb", nullable: true),
                    IngressConfig = table.Column<string>(type: "jsonb", nullable: true),
                    ProvisionedBy = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ActivatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_tenant_provisions", x => x.TenantId);
                });

            migrationBuilder.CreateTable(
                name: "threat_defense_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ThreatType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    SourceIp = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    RequestPath = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    PayloadSignature = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Nonce = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    ThreatDetails = table.Column<string>(type: "jsonb", nullable: true),
                    Action = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    CircuitBreakerTripped = table.Column<bool>(type: "boolean", nullable: false),
                    DetectedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_threat_defense_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "validation_gate_results",
                columns: table => new
                {
                    ResultId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    GateName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    MonitoringLive = table.Column<bool>(type: "boolean", nullable: false),
                    LogsVerified = table.Column<bool>(type: "boolean", nullable: false),
                    SecurityActive = table.Column<bool>(type: "boolean", nullable: false),
                    RailsValidated = table.Column<bool>(type: "boolean", nullable: false),
                    FailoverTested = table.Column<bool>(type: "boolean", nullable: false),
                    ReportingActive = table.Column<bool>(type: "boolean", nullable: false),
                    CheckDetails = table.Column<string>(type: "jsonb", nullable: true),
                    Blockers = table.Column<string>(type: "jsonb", nullable: true),
                    ValidatedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ValidatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_validation_gate_results", x => x.ResultId);
                });

            migrationBuilder.CreateTable(
                name: "zero_trust_policies",
                columns: table => new
                {
                    PolicyId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TenantId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PolicyName = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PolicyType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Rules = table.Column<string>(type: "jsonb", nullable: true),
                    DeviceFingerprints = table.Column<string>(type: "jsonb", nullable: true),
                    GeoVelocityConfig = table.Column<string>(type: "jsonb", nullable: true),
                    BehavioralBaseline = table.Column<string>(type: "jsonb", nullable: true),
                    PrivilegeAnomalyConfig = table.Column<string>(type: "jsonb", nullable: true),
                    ContinuousAuthEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    ReauthIntervalMinutes = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_zero_trust_policies", x => x.PolicyId);
                });

            migrationBuilder.CreateTable(
                name: "bank_application_audit_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_application_audit_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_application_audit_events_bank_applications_Application~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_application_documents",
                columns: table => new
                {
                    DocumentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FileName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ContentType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    FileSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    FileHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    BlobStoragePath = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    ScanStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true, defaultValue: "pending"),
                    ScanResult = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    DocumentType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsEncrypted = table.Column<bool>(type: "boolean", nullable: false, defaultValue: true),
                    UploadedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_application_documents", x => x.DocumentId);
                    table.ForeignKey(
                        name: "FK_bank_application_documents_bank_applications_ApplicationId",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_application_state_transitions",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FromStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ToStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    TriggeredBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_application_state_transitions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_application_state_transitions_bank_applications_Applic~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_compliance_mappings",
                columns: table => new
                {
                    MappingId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Framework = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ControlId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ControlDescription = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ComplianceStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Evidence = table.Column<string>(type: "jsonb", nullable: true),
                    GapAnalysis = table.Column<string>(type: "jsonb", nullable: true),
                    LastAssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    NextReviewAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_compliance_mappings", x => x.MappingId);
                    table.ForeignKey(
                        name: "FK_entity_compliance_mappings_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_config_versions",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    ConfigType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ConfigData = table.Column<string>(type: "jsonb", nullable: true),
                    ChangedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ChangeReason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_config_versions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_entity_config_versions_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_credentials",
                columns: table => new
                {
                    CredentialId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CredentialType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CredentialValue = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Metadata = table.Column<string>(type: "jsonb", nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    IssuedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastUsedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastRotatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UsageCount = table.Column<int>(type: "integer", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_credentials", x => x.CredentialId);
                    table.ForeignKey(
                        name: "FK_entity_credentials_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_governance_policies",
                columns: table => new
                {
                    PolicyId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PolicyType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    PolicyName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    PolicyRules = table.Column<string>(type: "jsonb", nullable: true),
                    EnforcementLevel = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    IsActive = table.Column<bool>(type: "boolean", nullable: false),
                    Version = table.Column<int>(type: "integer", nullable: false),
                    CreatedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_governance_policies", x => x.PolicyId);
                    table.ForeignKey(
                        name: "FK_entity_governance_policies_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_integrations",
                columns: table => new
                {
                    IntegrationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    IntegrationType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Protocol = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Endpoint = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    SchemaMapping = table.Column<string>(type: "jsonb", nullable: true),
                    TransformationRules = table.Column<string>(type: "jsonb", nullable: true),
                    ReconciliationConfig = table.Column<string>(type: "jsonb", nullable: true),
                    ReplayConfig = table.Column<string>(type: "jsonb", nullable: true),
                    IdempotencyConfig = table.Column<string>(type: "jsonb", nullable: true),
                    HealthStatus = table.Column<string>(type: "jsonb", nullable: true),
                    Metrics = table.Column<string>(type: "jsonb", nullable: true),
                    ConfigVersion = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastSyncAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_integrations", x => x.IntegrationId);
                    table.ForeignKey(
                        name: "FK_entity_integrations_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_risk_assessments",
                columns: table => new
                {
                    AssessmentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OverallRiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    BehaviorScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    UptimeScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ComplianceScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    AnomalyScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    IncidentScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskFactors = table.Column<string>(type: "jsonb", nullable: true),
                    Mitigations = table.Column<string>(type: "jsonb", nullable: true),
                    RiskLevel = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    AssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    NextAssessmentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_risk_assessments", x => x.AssessmentId);
                    table.ForeignKey(
                        name: "FK_entity_risk_assessments_entities_EntityId",
                        column: x => x.EntityId,
                        principalTable: "entities",
                        principalColumn: "EntityId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_application_audit_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_application_audit_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_entity_application_audit_events_entity_applications_Applica~",
                        column: x => x.ApplicationId,
                        principalTable: "entity_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_application_documents",
                columns: table => new
                {
                    DocumentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FileName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ContentType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    FileSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    FileHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    BlobStoragePath = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    ScanStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    ScanResult = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    DocumentType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsEncrypted = table.Column<bool>(type: "boolean", nullable: false),
                    SignedUrl = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    SignedUrlExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UploadedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RetentionExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_application_documents", x => x.DocumentId);
                    table.ForeignKey(
                        name: "FK_entity_application_documents_entity_applications_Applicatio~",
                        column: x => x.ApplicationId,
                        principalTable: "entity_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_application_state_transitions",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FromStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ToStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    TriggeredBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_application_state_transitions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_entity_application_state_transitions_entity_applications_Ap~",
                        column: x => x.ApplicationId,
                        principalTable: "entity_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "entity_verification_results",
                columns: table => new
                {
                    VerificationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CheckType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Details = table.Column<string>(type: "jsonb", nullable: true),
                    ConfidenceScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Source = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_verification_results", x => x.VerificationId);
                    table.ForeignKey(
                        name: "FK_entity_verification_results_entity_applications_Application~",
                        column: x => x.ApplicationId,
                        principalTable: "entity_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_application_audit_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EventType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Actor = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    EventData = table.Column<string>(type: "jsonb", nullable: true),
                    IpAddress = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_application_audit_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_application_audit_events_partner_applications_Appli~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_application_documents",
                columns: table => new
                {
                    DocumentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FileName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ContentType = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    FileSizeBytes = table.Column<long>(type: "bigint", nullable: false),
                    FileHash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    BlobStoragePath = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    ScanStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    ScanResult = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    DocumentType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    IsEncrypted = table.Column<bool>(type: "boolean", nullable: false),
                    SignedUrl = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    SignedUrlExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UploadedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RetentionExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_application_documents", x => x.DocumentId);
                    table.ForeignKey(
                        name: "FK_partner_application_documents_partner_applications_Applicat~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_application_state_transitions",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    FromStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ToStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    TriggeredBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Reason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    TransitionedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_application_state_transitions", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_application_state_transitions_partner_applications_~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_verification_results",
                columns: table => new
                {
                    VerificationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CheckType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Details = table.Column<string>(type: "jsonb", nullable: true),
                    ConfidenceScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Source = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_verification_results", x => x.VerificationId);
                    table.ForeignKey(
                        name: "FK_partner_verification_results_partner_applications_Applicati~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_compliance_mappings",
                columns: table => new
                {
                    MappingId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Framework = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    ControlId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ControlDescription = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ComplianceStatus = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Evidence = table.Column<string>(type: "jsonb", nullable: true),
                    GapAnalysis = table.Column<string>(type: "jsonb", nullable: true),
                    LastAssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    NextReviewAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_compliance_mappings", x => x.MappingId);
                    table.ForeignKey(
                        name: "FK_partner_compliance_mappings_partners_PartnerId",
                        column: x => x.PartnerId,
                        principalTable: "partners",
                        principalColumn: "PartnerId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_credentials",
                columns: table => new
                {
                    CredentialId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    CredentialType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Platform = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    PlatformScopes = table.Column<string>(type: "jsonb", nullable: true),
                    PlatformSigningKeys = table.Column<string>(type: "jsonb", nullable: true),
                    CredentialValue = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Metadata = table.Column<string>(type: "jsonb", nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    IssuedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastUsedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    LastRotatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UsageCount = table.Column<int>(type: "integer", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_credentials", x => x.CredentialId);
                    table.ForeignKey(
                        name: "FK_partner_credentials_partners_PartnerId",
                        column: x => x.PartnerId,
                        principalTable: "partners",
                        principalColumn: "PartnerId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_integrations",
                columns: table => new
                {
                    IntegrationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Platform = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    IntegrationType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Protocol = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Endpoint = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    SchemaMapping = table.Column<string>(type: "jsonb", nullable: true),
                    TransformationRules = table.Column<string>(type: "jsonb", nullable: true),
                    ValidationRules = table.Column<string>(type: "jsonb", nullable: true),
                    NormalizationConfig = table.Column<string>(type: "jsonb", nullable: true),
                    SyncConfig = table.Column<string>(type: "jsonb", nullable: true),
                    HealthStatus = table.Column<string>(type: "jsonb", nullable: true),
                    Metrics = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    LastSyncAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_integrations", x => x.IntegrationId);
                    table.ForeignKey(
                        name: "FK_partner_integrations_partners_PartnerId",
                        column: x => x.PartnerId,
                        principalTable: "partners",
                        principalColumn: "PartnerId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_maturity_scores",
                columns: table => new
                {
                    ScoreId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OverallScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    SecurityPostureScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    UptimeScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    LatencyScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    SchemaComplianceScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ReliabilityScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    AutomationScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    ScoreBreakdown = table.Column<string>(type: "jsonb", nullable: true),
                    UpgradeRoadmap = table.Column<string>(type: "jsonb", nullable: true),
                    Recommendations = table.Column<string>(type: "jsonb", nullable: true),
                    ScoredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_maturity_scores", x => x.ScoreId);
                    table.ForeignKey(
                        name: "FK_partner_maturity_scores_partners_PartnerId",
                        column: x => x.PartnerId,
                        principalTable: "partners",
                        principalColumn: "PartnerId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_risk_assessments",
                columns: table => new
                {
                    AssessmentId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OverallRiskScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskScoreKoreNet = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskScoreKoreNation = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    Platform = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    BehaviorScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    UptimeScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    AnomalyScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    SchemaViolationScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    IncidentScore = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    RiskFactors = table.Column<string>(type: "jsonb", nullable: true),
                    Mitigations = table.Column<string>(type: "jsonb", nullable: true),
                    RiskLevel = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    AssessedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    NextAssessmentAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AuditHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_risk_assessments", x => x.AssessmentId);
                    table.ForeignKey(
                        name: "FK_partner_risk_assessments_partners_PartnerId",
                        column: x => x.PartnerId,
                        principalTable: "partners",
                        principalColumn: "PartnerId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_payment_status_view_uetr",
                schema: "settlement",
                table: "payment_status_view",
                column: "uetr");

            migrationBuilder.CreateIndex(
                name: "IX_bank_application_audit_events_ApplicationId",
                table: "bank_application_audit_events",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_application_audit_events_EventType",
                table: "bank_application_audit_events",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_bank_application_documents_ApplicationId",
                table: "bank_application_documents",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_application_state_transitions_ApplicationId",
                table: "bank_application_state_transitions",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_applications_IdempotencyKey",
                table: "bank_applications",
                column: "IdempotencyKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bank_applications_JurisdictionCountry",
                table: "bank_applications",
                column: "JurisdictionCountry");

            migrationBuilder.CreateIndex(
                name: "IX_bank_applications_Status",
                table: "bank_applications",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_bank_applications_SubmittedByEmail",
                table: "bank_applications",
                column: "SubmittedByEmail");

            migrationBuilder.CreateIndex(
                name: "IX_config_map_entries_Status",
                table: "config_map_entries",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_config_map_entries_TenantId",
                table: "config_map_entries",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_config_map_entries_TenantId_ConfigType_ConfigKey",
                table: "config_map_entries",
                columns: new[] { "TenantId", "ConfigType", "ConfigKey" });

            migrationBuilder.CreateIndex(
                name: "IX_entity_application_audit_events_ApplicationId",
                table: "entity_application_audit_events",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_application_documents_ApplicationId",
                table: "entity_application_documents",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_application_state_transitions_ApplicationId",
                table: "entity_application_state_transitions",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_compliance_mappings_EntityId",
                table: "entity_compliance_mappings",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_config_versions_EntityId",
                table: "entity_config_versions",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_credentials_EntityId",
                table: "entity_credentials",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_governance_policies_EntityId",
                table: "entity_governance_policies",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_integrations_EntityId",
                table: "entity_integrations",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_risk_assessments_EntityId",
                table: "entity_risk_assessments",
                column: "EntityId");

            migrationBuilder.CreateIndex(
                name: "IX_entity_verification_results_ApplicationId",
                table: "entity_verification_results",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_module_registrations_ModuleType",
                table: "module_registrations",
                column: "ModuleType");

            migrationBuilder.CreateIndex(
                name: "IX_module_registrations_Status",
                table: "module_registrations",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_module_registrations_TenantId",
                table: "module_registrations",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_application_audit_events_ApplicationId",
                table: "partner_application_audit_events",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_application_documents_ApplicationId",
                table: "partner_application_documents",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_application_state_transitions_ApplicationId",
                table: "partner_application_state_transitions",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_compliance_mappings_PartnerId",
                table: "partner_compliance_mappings",
                column: "PartnerId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_credentials_PartnerId",
                table: "partner_credentials",
                column: "PartnerId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_integrations_PartnerId",
                table: "partner_integrations",
                column: "PartnerId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_maturity_scores_PartnerId",
                table: "partner_maturity_scores",
                column: "PartnerId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_risk_assessments_PartnerId",
                table: "partner_risk_assessments",
                column: "PartnerId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_verification_results_ApplicationId",
                table: "partner_verification_results",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_platform_audit_trail_EntityType_EntityId",
                table: "platform_audit_trail",
                columns: new[] { "EntityType", "EntityId" });

            migrationBuilder.CreateIndex(
                name: "IX_platform_audit_trail_EventType",
                table: "platform_audit_trail",
                column: "EventType");

            migrationBuilder.CreateIndex(
                name: "IX_platform_audit_trail_OccurredAt",
                table: "platform_audit_trail",
                column: "OccurredAt");

            migrationBuilder.CreateIndex(
                name: "IX_platform_audit_trail_TenantId",
                table: "platform_audit_trail",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_rail_maturity_scores_RailId",
                table: "rail_maturity_scores",
                column: "RailId");

            migrationBuilder.CreateIndex(
                name: "IX_rail_maturity_scores_TenantId",
                table: "rail_maturity_scores",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_rail_maturity_scores_TenantId_RailId_ScoredAt",
                table: "rail_maturity_scores",
                columns: new[] { "TenantId", "RailId", "ScoredAt" });

            migrationBuilder.CreateIndex(
                name: "IX_rail_provisions_RailType",
                table: "rail_provisions",
                column: "RailType");

            migrationBuilder.CreateIndex(
                name: "IX_rail_provisions_Status",
                table: "rail_provisions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_rail_provisions_TenantId",
                table: "rail_provisions",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_report_artifacts_SubscriptionId",
                table: "report_artifacts",
                column: "SubscriptionId");

            migrationBuilder.CreateIndex(
                name: "IX_report_artifacts_TenantId",
                table: "report_artifacts",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_report_subscriptions_ReportType",
                table: "report_subscriptions",
                column: "ReportType");

            migrationBuilder.CreateIndex(
                name: "IX_report_subscriptions_Status",
                table: "report_subscriptions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_report_subscriptions_TenantId",
                table: "report_subscriptions",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_chat_conversations_Persona",
                table: "sentinel_chat_conversations",
                column: "Persona");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_chat_conversations_Status",
                table: "sentinel_chat_conversations",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_chat_conversations_TenantId",
                table: "sentinel_chat_conversations",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_sentinel_chat_messages_ConversationId",
                table: "sentinel_chat_messages",
                column: "ConversationId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_configurations_RailId",
                table: "settlement_configurations",
                column: "RailId");

            migrationBuilder.CreateIndex(
                name: "IX_settlement_configurations_TenantId",
                table: "settlement_configurations",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_sre_metrics_snapshots_TenantId_ServiceName_RecordedAt",
                table: "sre_metrics_snapshots",
                columns: new[] { "TenantId", "ServiceName", "RecordedAt" });

            migrationBuilder.CreateIndex(
                name: "IX_sre_slo_definitions_ServiceName",
                table: "sre_slo_definitions",
                column: "ServiceName");

            migrationBuilder.CreateIndex(
                name: "IX_sre_slo_definitions_Status",
                table: "sre_slo_definitions",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_sre_slo_definitions_TenantId",
                table: "sre_slo_definitions",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_tenant_credentials_AdminEmail",
                table: "tenant_credentials",
                column: "AdminEmail");

            migrationBuilder.CreateIndex(
                name: "IX_tenant_credentials_Status",
                table: "tenant_credentials",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_tenant_credentials_TenantId",
                table: "tenant_credentials",
                column: "TenantId");

            migrationBuilder.CreateIndex(
                name: "IX_tenant_provisions_ApplicationId",
                table: "tenant_provisions",
                column: "ApplicationId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_tenant_provisions_BankSlug",
                table: "tenant_provisions",
                column: "BankSlug",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_tenant_provisions_Status",
                table: "tenant_provisions",
                column: "Status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "asset_applications");

            migrationBuilder.DropTable(
                name: "asset_audit_log");

            migrationBuilder.DropTable(
                name: "asset_capability_contracts");

            migrationBuilder.DropTable(
                name: "asset_dissolution_records");

            migrationBuilder.DropTable(
                name: "asset_integrations");

            migrationBuilder.DropTable(
                name: "asset_liquidity_events");

            migrationBuilder.DropTable(
                name: "asset_liquidity_profiles");

            migrationBuilder.DropTable(
                name: "asset_monetisation_records");

            migrationBuilder.DropTable(
                name: "asset_monitoring_events");

            migrationBuilder.DropTable(
                name: "asset_reporting_subscriptions");

            migrationBuilder.DropTable(
                name: "asset_risk_scores");

            migrationBuilder.DropTable(
                name: "asset_tokenisation_records");

            migrationBuilder.DropTable(
                name: "assets");

            migrationBuilder.DropTable(
                name: "bank_application_audit_events");

            migrationBuilder.DropTable(
                name: "bank_application_documents");

            migrationBuilder.DropTable(
                name: "bank_application_state_transitions");

            migrationBuilder.DropTable(
                name: "compliance_policies");

            migrationBuilder.DropTable(
                name: "config_map_entries");

            migrationBuilder.DropTable(
                name: "country_application_audit_events");

            migrationBuilder.DropTable(
                name: "country_application_documents");

            migrationBuilder.DropTable(
                name: "country_application_state_transitions");

            migrationBuilder.DropTable(
                name: "country_applications");

            migrationBuilder.DropTable(
                name: "credential_lifecycle_entries");

            migrationBuilder.DropTable(
                name: "entity_application_audit_events");

            migrationBuilder.DropTable(
                name: "entity_application_documents");

            migrationBuilder.DropTable(
                name: "entity_application_state_transitions");

            migrationBuilder.DropTable(
                name: "entity_audit_trail");

            migrationBuilder.DropTable(
                name: "entity_compliance_mappings");

            migrationBuilder.DropTable(
                name: "entity_config_versions");

            migrationBuilder.DropTable(
                name: "entity_credentials");

            migrationBuilder.DropTable(
                name: "entity_governance_policies");

            migrationBuilder.DropTable(
                name: "entity_integrations");

            migrationBuilder.DropTable(
                name: "entity_metrics_snapshots");

            migrationBuilder.DropTable(
                name: "entity_risk_assessments");

            migrationBuilder.DropTable(
                name: "entity_security_events");

            migrationBuilder.DropTable(
                name: "entity_verification_results");

            migrationBuilder.DropTable(
                name: "governance_audit_logs");

            migrationBuilder.DropTable(
                name: "kingdom_application_audit_events");

            migrationBuilder.DropTable(
                name: "kingdom_application_documents");

            migrationBuilder.DropTable(
                name: "kingdom_application_state_transitions");

            migrationBuilder.DropTable(
                name: "kingdom_applications");

            migrationBuilder.DropTable(
                name: "module_registrations");

            migrationBuilder.DropTable(
                name: "nation_compliance_evidence");

            migrationBuilder.DropTable(
                name: "nation_report_subscriptions");

            migrationBuilder.DropTable(
                name: "nation_sovereign_audit_log");

            migrationBuilder.DropTable(
                name: "nation_tenant_credentials");

            migrationBuilder.DropTable(
                name: "nation_tenant_modules");

            migrationBuilder.DropTable(
                name: "nation_tenant_roles");

            migrationBuilder.DropTable(
                name: "nation_tenants");

            migrationBuilder.DropTable(
                name: "onboarding_approvals");

            migrationBuilder.DropTable(
                name: "onboarding_artifacts");

            migrationBuilder.DropTable(
                name: "onboarding_cases");

            migrationBuilder.DropTable(
                name: "onboarding_state_events");

            migrationBuilder.DropTable(
                name: "onboarding_tasks");

            migrationBuilder.DropTable(
                name: "optimization_recommendations");

            migrationBuilder.DropTable(
                name: "orchestration_events");

            migrationBuilder.DropTable(
                name: "partner_application_audit_events");

            migrationBuilder.DropTable(
                name: "partner_application_documents");

            migrationBuilder.DropTable(
                name: "partner_application_state_transitions");

            migrationBuilder.DropTable(
                name: "partner_audit_trail");

            migrationBuilder.DropTable(
                name: "partner_compliance_mappings");

            migrationBuilder.DropTable(
                name: "partner_credentials");

            migrationBuilder.DropTable(
                name: "partner_integrations");

            migrationBuilder.DropTable(
                name: "partner_maturity_scores");

            migrationBuilder.DropTable(
                name: "partner_metrics_snapshots");

            migrationBuilder.DropTable(
                name: "partner_risk_assessments");

            migrationBuilder.DropTable(
                name: "partner_sync_events");

            migrationBuilder.DropTable(
                name: "partner_verification_results");

            migrationBuilder.DropTable(
                name: "platform_audit_trail");

            migrationBuilder.DropTable(
                name: "playbook_audit_entries");

            migrationBuilder.DropTable(
                name: "playbook_documents");

            migrationBuilder.DropTable(
                name: "rail_maturity_scores");

            migrationBuilder.DropTable(
                name: "rail_provisions");

            migrationBuilder.DropTable(
                name: "reliability_events");

            migrationBuilder.DropTable(
                name: "report_artifacts");

            migrationBuilder.DropTable(
                name: "report_subscriptions");

            migrationBuilder.DropTable(
                name: "risk_assessments");

            migrationBuilder.DropTable(
                name: "security_events");

            migrationBuilder.DropTable(
                name: "sentinel_chat_conversations");

            migrationBuilder.DropTable(
                name: "sentinel_chat_messages");

            migrationBuilder.DropTable(
                name: "settlement_configurations");

            migrationBuilder.DropTable(
                name: "sre_metrics_snapshots");

            migrationBuilder.DropTable(
                name: "sre_slo_definitions");

            migrationBuilder.DropTable(
                name: "tenant_credentials");

            migrationBuilder.DropTable(
                name: "tenant_provisions");

            migrationBuilder.DropTable(
                name: "threat_defense_events");

            migrationBuilder.DropTable(
                name: "validation_gate_results");

            migrationBuilder.DropTable(
                name: "zero_trust_policies");

            migrationBuilder.DropTable(
                name: "bank_applications");

            migrationBuilder.DropTable(
                name: "entities");

            migrationBuilder.DropTable(
                name: "entity_applications");

            migrationBuilder.DropTable(
                name: "partners");

            migrationBuilder.DropTable(
                name: "partner_applications");

            migrationBuilder.DropIndex(
                name: "IX_payment_status_view_uetr",
                schema: "settlement",
                table: "payment_status_view");
        }
    }
}
