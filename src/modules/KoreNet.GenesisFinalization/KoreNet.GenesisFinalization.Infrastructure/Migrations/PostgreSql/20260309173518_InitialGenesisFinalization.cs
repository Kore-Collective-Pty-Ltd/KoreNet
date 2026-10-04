using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.GenesisFinalization.Infrastructure.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class InitialGenesisFinalization : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "genesis_finalization");

            migrationBuilder.EnsureSchema(
                name: "genesis_audit");

            migrationBuilder.EnsureSchema(
                name: "genesis_reports");

            migrationBuilder.EnsureSchema(
                name: "genesis_core");

            migrationBuilder.EnsureSchema(
                name: "genesis_ledger");

            migrationBuilder.EnsureSchema(
                name: "genesis_remediation");

            migrationBuilder.EnsureSchema(
                name: "genesis_topology");

            migrationBuilder.CreateTable(
                name: "account_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    account_class = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    currency = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    account_label = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    account_number = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    is_account_number_registered = table.Column<bool>(type: "boolean", nullable: false),
                    signatory_id = table.Column<Guid>(type: "uuid", nullable: true),
                    treasury_profile_id = table.Column<Guid>(type: "uuid", nullable: true),
                    vault_id = table.Column<Guid>(type: "uuid", nullable: true),
                    corridor_id = table.Column<Guid>(type: "uuid", nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    restrictions_json = table.Column<string>(type: "jsonb", nullable: true),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_account_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "corridor_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    correspondent = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    corridor_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    is_bidirectional = table.Column<bool>(type: "boolean", nullable: false),
                    supported_rails_json = table.Column<string>(type: "jsonb", nullable: true),
                    currency_routes_json = table.Column<string>(type: "jsonb", nullable: true),
                    settlement_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    compliance_profile_json = table.Column<string>(type: "jsonb", nullable: true),
                    operating_windows_json = table.Column<string>(type: "jsonb", nullable: true),
                    account_mappings_json = table.Column<string>(type: "jsonb", nullable: true),
                    toggle_exists = table.Column<bool>(type: "boolean", nullable: false),
                    activation_prerequisites_met = table.Column<bool>(type: "boolean", nullable: false),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_corridor_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_audit_entries",
                schema: "genesis_audit",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    section = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    action = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    entity_type = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    entity_id = table.Column<Guid>(type: "uuid", nullable: true),
                    entity_reference = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    is_successful = table.Column<bool>(type: "boolean", nullable: false),
                    detail_json = table.Column<string>(type: "jsonb", nullable: true),
                    correlation_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_genesis_audit_entries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_reports",
                schema: "genesis_reports",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    report_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    title = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    readiness_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    generated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    content_json = table.Column<string>(type: "jsonb", nullable: false),
                    content_csv = table.Column<string>(type: "text", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_genesis_reports", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_runs",
                schema: "genesis_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_label = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    total_sections = table.Column<int>(type: "integer", nullable: false),
                    completed_sections = table.Column<int>(type: "integer", nullable: false),
                    failed_sections = table.Column<int>(type: "integer", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    summary_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_genesis_runs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "genesis_section_results",
                schema: "genesis_core",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    section = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    entities_created = table.Column<int>(type: "integer", nullable: false),
                    entities_updated = table.Column<int>(type: "integer", nullable: false),
                    error_count = table.Column<int>(type: "integer", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    detail_json = table.Column<string>(type: "jsonb", nullable: true),
                    error_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_genesis_section_results", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "institution_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    country = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    registered_in_governance = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_treasury = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_vault = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_router = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_ledger = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_compliance = table.Column<bool>(type: "boolean", nullable: false),
                    registered_in_pulse = table.Column<bool>(type: "boolean", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_institution_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_merge_jobs",
                schema: "genesis_ledger",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    duplicates_detected = table.Column<int>(type: "integer", nullable: false),
                    duplicates_resolved = table.Column<int>(type: "integer", nullable: false),
                    hierarchies_merged = table.Column<int>(type: "integer", nullable: false),
                    balances_reconciled = table.Column<int>(type: "integer", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    merge_strategy_json = table.Column<string>(type: "jsonb", nullable: true),
                    result_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_ledger_merge_jobs", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_sync_events",
                schema: "genesis_ledger",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    ledger_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    checksum_value = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    cross_node_parity_confirmed = table.Column<bool>(type: "boolean", nullable: false),
                    started_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    detail_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_ledger_sync_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "liquidity_routes",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    direction = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    route_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    liquidity_bands_json = table.Column<string>(type: "jsonb", nullable: true),
                    reserve_protection_json = table.Column<string>(type: "jsonb", nullable: true),
                    exposure_caps_json = table.Column<string>(type: "jsonb", nullable: true),
                    currency_preferences_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_liquidity_routes", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "payment_remediation_tasks",
                schema: "genesis_remediation",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    anomaly_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    status = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    description = table.Column<string>(type: "character varying(2048)", maxLength: 2048, nullable: false),
                    affected_entity_ref = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    recommended_action = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    resolved_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    resolution_notes = table.Column<string>(type: "character varying(2048)", maxLength: 2048, nullable: true),
                    detail_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_payment_remediation_tasks", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "signatory_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    full_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    role = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_sole_signatory = table.Column<bool>(type: "boolean", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    mandate_document_ref = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    specimen_signature_ref = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    authority_scopes_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_signatory_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "toggle_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    toggle_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    toggle_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    is_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    dependency_graph_json = table.Column<string>(type: "jsonb", nullable: true),
                    approval_path_json = table.Column<string>(type: "jsonb", nullable: true),
                    environment_scope = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_toggle_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "topology_graph_entries",
                schema: "genesis_topology",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    graph_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    node_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    node_type = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    node_entity_id = table.Column<Guid>(type: "uuid", nullable: true),
                    parent_node_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    parent_entity_id = table.Column<Guid>(type: "uuid", nullable: true),
                    is_registered = table.Column<bool>(type: "boolean", nullable: false),
                    metadata_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_topology_graph_entries", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "treasury_profiles",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    treasury_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_root = table.Column<bool>(type: "boolean", nullable: false),
                    parent_treasury_id = table.Column<Guid>(type: "uuid", nullable: true),
                    desk = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    account_mappings_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_treasury_profiles", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "vault_hydration_events",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    run_id = table.Column<Guid>(type: "uuid", nullable: false),
                    vault_id = table.Column<Guid>(type: "uuid", nullable: false),
                    vault_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    event_type = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_successful = table.Column<bool>(type: "boolean", nullable: false),
                    detail_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_vault_hydration_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "vault_records",
                schema: "genesis_finalization",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    institution_id = table.Column<Guid>(type: "uuid", nullable: false),
                    vault_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    vault_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    treasury_binding_id = table.Column<Guid>(type: "uuid", nullable: true),
                    signatory_policy_id = table.Column<Guid>(type: "uuid", nullable: true),
                    currency_buckets_json = table.Column<string>(type: "jsonb", nullable: true),
                    account_pairing_json = table.Column<string>(type: "jsonb", nullable: true),
                    routing_rules_json = table.Column<string>(type: "jsonb", nullable: true),
                    liquidity_thresholds_json = table.Column<string>(type: "jsonb", nullable: true),
                    reserve_buffers_json = table.Column<string>(type: "jsonb", nullable: true),
                    capabilities_json = table.Column<string>(type: "jsonb", nullable: true),
                    tenant_id = table.Column<Guid>(type: "uuid", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_by = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("pk_vault_records", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "ix_account_records_institution_id",
                schema: "genesis_finalization",
                table: "account_records",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_account_records_institution_id_account_class_currency",
                schema: "genesis_finalization",
                table: "account_records",
                columns: new[] { "institution_id", "account_class", "currency" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_account_records_tenant_id",
                schema: "genesis_finalization",
                table: "account_records",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_corridor_records_institution_id",
                schema: "genesis_finalization",
                table: "corridor_records",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_corridor_records_institution_id_correspondent",
                schema: "genesis_finalization",
                table: "corridor_records",
                columns: new[] { "institution_id", "correspondent" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_corridor_records_tenant_id",
                schema: "genesis_finalization",
                table: "corridor_records",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_audit_entries_correlation_id",
                schema: "genesis_audit",
                table: "genesis_audit_entries",
                column: "correlation_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_audit_entries_run_id",
                schema: "genesis_audit",
                table: "genesis_audit_entries",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_audit_entries_tenant_id",
                schema: "genesis_audit",
                table: "genesis_audit_entries",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_reports_run_id_report_type",
                schema: "genesis_reports",
                table: "genesis_reports",
                columns: new[] { "run_id", "report_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_genesis_reports_tenant_id",
                schema: "genesis_reports",
                table: "genesis_reports",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_runs_started_at",
                schema: "genesis_core",
                table: "genesis_runs",
                column: "started_at");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_runs_tenant_id",
                schema: "genesis_core",
                table: "genesis_runs",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_section_results_run_id",
                schema: "genesis_core",
                table: "genesis_section_results",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_genesis_section_results_run_id_section",
                schema: "genesis_core",
                table: "genesis_section_results",
                columns: new[] { "run_id", "section" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_genesis_section_results_tenant_id",
                schema: "genesis_core",
                table: "genesis_section_results",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_institution_records_institution_name",
                schema: "genesis_finalization",
                table: "institution_records",
                column: "institution_name");

            migrationBuilder.CreateIndex(
                name: "ix_institution_records_tenant_id",
                schema: "genesis_finalization",
                table: "institution_records",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_ledger_merge_jobs_run_id",
                schema: "genesis_ledger",
                table: "ledger_merge_jobs",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_ledger_merge_jobs_run_id_ledger_type",
                schema: "genesis_ledger",
                table: "ledger_merge_jobs",
                columns: new[] { "run_id", "ledger_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_ledger_merge_jobs_tenant_id",
                schema: "genesis_ledger",
                table: "ledger_merge_jobs",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_ledger_sync_events_run_id",
                schema: "genesis_ledger",
                table: "ledger_sync_events",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_ledger_sync_events_run_id_ledger_type",
                schema: "genesis_ledger",
                table: "ledger_sync_events",
                columns: new[] { "run_id", "ledger_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_ledger_sync_events_tenant_id",
                schema: "genesis_ledger",
                table: "ledger_sync_events",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_liquidity_routes_institution_id",
                schema: "genesis_finalization",
                table: "liquidity_routes",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_liquidity_routes_institution_id_direction",
                schema: "genesis_finalization",
                table: "liquidity_routes",
                columns: new[] { "institution_id", "direction" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_liquidity_routes_tenant_id",
                schema: "genesis_finalization",
                table: "liquidity_routes",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_payment_remediation_tasks_run_id",
                schema: "genesis_remediation",
                table: "payment_remediation_tasks",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_payment_remediation_tasks_tenant_id",
                schema: "genesis_remediation",
                table: "payment_remediation_tasks",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_signatory_records_institution_id",
                schema: "genesis_finalization",
                table: "signatory_records",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_signatory_records_tenant_id",
                schema: "genesis_finalization",
                table: "signatory_records",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_toggle_records_institution_id",
                schema: "genesis_finalization",
                table: "toggle_records",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_toggle_records_institution_id_toggle_type",
                schema: "genesis_finalization",
                table: "toggle_records",
                columns: new[] { "institution_id", "toggle_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_toggle_records_tenant_id",
                schema: "genesis_finalization",
                table: "toggle_records",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_topology_graph_entries_graph_type",
                schema: "genesis_topology",
                table: "topology_graph_entries",
                column: "graph_type");

            migrationBuilder.CreateIndex(
                name: "ix_topology_graph_entries_run_id",
                schema: "genesis_topology",
                table: "topology_graph_entries",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_topology_graph_entries_tenant_id",
                schema: "genesis_topology",
                table: "topology_graph_entries",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_treasury_profiles_institution_id",
                schema: "genesis_finalization",
                table: "treasury_profiles",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_treasury_profiles_parent_treasury_id",
                schema: "genesis_finalization",
                table: "treasury_profiles",
                column: "parent_treasury_id");

            migrationBuilder.CreateIndex(
                name: "ix_treasury_profiles_tenant_id",
                schema: "genesis_finalization",
                table: "treasury_profiles",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_vault_hydration_events_run_id",
                schema: "genesis_finalization",
                table: "vault_hydration_events",
                column: "run_id");

            migrationBuilder.CreateIndex(
                name: "ix_vault_hydration_events_tenant_id",
                schema: "genesis_finalization",
                table: "vault_hydration_events",
                column: "tenant_id");

            migrationBuilder.CreateIndex(
                name: "ix_vault_hydration_events_vault_id",
                schema: "genesis_finalization",
                table: "vault_hydration_events",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "ix_vault_records_institution_id",
                schema: "genesis_finalization",
                table: "vault_records",
                column: "institution_id");

            migrationBuilder.CreateIndex(
                name: "ix_vault_records_institution_id_vault_type",
                schema: "genesis_finalization",
                table: "vault_records",
                columns: new[] { "institution_id", "vault_type" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "ix_vault_records_tenant_id",
                schema: "genesis_finalization",
                table: "vault_records",
                column: "tenant_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "account_records",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "corridor_records",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "genesis_audit_entries",
                schema: "genesis_audit");

            migrationBuilder.DropTable(
                name: "genesis_reports",
                schema: "genesis_reports");

            migrationBuilder.DropTable(
                name: "genesis_runs",
                schema: "genesis_core");

            migrationBuilder.DropTable(
                name: "genesis_section_results",
                schema: "genesis_core");

            migrationBuilder.DropTable(
                name: "institution_records",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "ledger_merge_jobs",
                schema: "genesis_ledger");

            migrationBuilder.DropTable(
                name: "ledger_sync_events",
                schema: "genesis_ledger");

            migrationBuilder.DropTable(
                name: "liquidity_routes",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "payment_remediation_tasks",
                schema: "genesis_remediation");

            migrationBuilder.DropTable(
                name: "signatory_records",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "toggle_records",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "topology_graph_entries",
                schema: "genesis_topology");

            migrationBuilder.DropTable(
                name: "treasury_profiles",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "vault_hydration_events",
                schema: "genesis_finalization");

            migrationBuilder.DropTable(
                name: "vault_records",
                schema: "genesis_finalization");
        }
    }
}
