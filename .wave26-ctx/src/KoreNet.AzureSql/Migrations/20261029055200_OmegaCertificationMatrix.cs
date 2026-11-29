using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class OmegaCertificationMatrix : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "omega_capabilities",
                schema: "certification",
                columns: table => new
                {
                    capability_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    name = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    scope = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    certification_scope = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    version = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    implementation_owner = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    implemented_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source_repositories = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    service_dependencies = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    infrastructure_dependencies = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    api_contracts = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    event_contracts = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    database_dependencies = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    security_requirements = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    operational_requirements = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    required_test_suites = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    required_audit_controls = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    current_status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    quality_score = table.Column<decimal>(type: "decimal(6,2)", precision: 6, scale: 2, nullable: true),
                    dimensions_passing = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    gates_passing = table.Column<int>(type: "int", nullable: false, defaultValue: 0),
                    last_evaluated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    next_evaluation_due = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    created_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    updated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_capabilities", x => x.capability_pk);
                    table.CheckConstraint("CK_omega_capabilities_counts", "[dimensions_passing] BETWEEN 0 AND 16 AND [gates_passing] BETWEEN 0 AND 8");
                    table.CheckConstraint("CK_omega_capabilities_scope", "[scope] IN ('OMEGA','ABIF','SERVICE')");
                    table.CheckConstraint("CK_omega_capabilities_status", "[current_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED')");
                });

            migrationBuilder.CreateTable(
                name: "omega_scorecard_weights",
                schema: "certification",
                columns: table => new
                {
                    weight_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    weight_set = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    group = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    weight = table.Column<decimal>(type: "decimal(5,4)", precision: 5, scale: 4, nullable: false),
                    dimensions = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    updated_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    updated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_scorecard_weights", x => x.weight_pk);
                    table.CheckConstraint("CK_omega_weights_range", "[weight] > 0 AND [weight] <= 1");
                });

            migrationBuilder.CreateTable(
                name: "omega_dimension_assessments",
                schema: "certification",
                columns: table => new
                {
                    assessment_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    dimension = table.Column<string>(type: "nvarchar(4)", maxLength: 4, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    outcome = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    evidence_root_sha256 = table.Column<string>(type: "char(64)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    evaluated_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    evaluated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_dimension_assessments", x => x.assessment_pk);
                    table.CheckConstraint("CK_omega_assessments_dimension", "[dimension] IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11','C12','C13','C14','C15','C16')");
                    table.CheckConstraint("CK_omega_assessments_outcome", "[outcome] IN ('PASS','FAIL','NOT_EVALUATED','BLOCKED')");
                    table.CheckConstraint("CK_omega_assessments_pass_has_evidence", "[outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL");
                    table.ForeignKey(
                        name: "FK_omega_dimension_assessments_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_drift_signals",
                schema: "certification",
                columns: table => new
                {
                    drift_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    signal_type = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    severity = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    source = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    detected_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    resolved_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_drift_signals", x => x.drift_pk);
                    table.CheckConstraint("CK_omega_drift_resolution_paired", "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END");
                    table.CheckConstraint("CK_omega_drift_severity", "[severity] IN ('CRITICAL','HIGH','MEDIUM','LOW')");
                    table.CheckConstraint("CK_omega_drift_type", "[signal_type] IN ('SOURCE_CHANGE','DEPLOYMENT_CHANGE','CONFIGURATION_DRIFT','SECURITY_VULNERABILITY','CERTIFICATE_EXPIRY','SECRET_ROTATION','API_CONTRACT_CHANGE','EVENT_SCHEMA_CHANGE','DATABASE_MIGRATION','DEPENDENCY_FAILURE','RUNTIME_FAILURE','PERFORMANCE_DEGRADATION','AUDIT_CONTROL_FAILURE','MISSING_FINANCIAL_EVIDENCE','INSTITUTIONAL_PERMISSION_CHANGE','EVIDENCE_EXPIRY')");
                    table.ForeignKey(
                        name: "FK_omega_drift_signals_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_evidence_items",
                schema: "certification",
                columns: table => new
                {
                    evidence_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    evidence_type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    dimension = table.Column<string>(type: "nvarchar(4)", maxLength: 4, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    provenance = table.Column<string>(type: "nvarchar(24)", maxLength: 24, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    artefact_pk = table.Column<long>(type: "bigint", nullable: true),
                    uri = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    scope = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    producer = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    valid = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    retention_policy = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    issued_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    expires_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    recorded_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_evidence_items", x => x.evidence_pk);
                    table.CheckConstraint("CK_omega_evidence_dimension", "[dimension] IS NULL OR [dimension] IN ('C01','C02','C03','C04','C05','C06','C07','C08','C09','C10','C11','C12','C13','C14','C15','C16')");
                    table.CheckConstraint("CK_omega_evidence_located", "[artefact_pk] IS NOT NULL OR [uri] IS NOT NULL");
                    table.CheckConstraint("CK_omega_evidence_provenance", "[provenance] IN ('EXTERNAL_BANK','EXTERNAL_PROVIDER','INTERNAL_GENERATED','DERIVED')");
                    table.CheckConstraint("CK_omega_evidence_sha256_length", "LEN([sha256]) = 64");
                    table.CheckConstraint("CK_omega_evidence_type", "[evidence_type] IN ('SOURCE_CODE','BUILD','TEST_RESULT','SECURITY_SCAN','DEPLOYMENT_RECORD','RUNTIME_HEALTH','INTEGRATION_TEST','FINANCIAL_CONTROL','RECONCILIATION','PERFORMANCE_BENCHMARK','AUDIT_FINDING','OPERATIONAL_MONITORING','APPROVAL_RECORD')");
                    table.ForeignKey(
                        name: "FK_omega_evidence_items_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_gate_results",
                schema: "certification",
                columns: table => new
                {
                    gate_result_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    gate = table.Column<string>(type: "nvarchar(4)", maxLength: 4, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    outcome = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    evidence_root_sha256 = table.Column<string>(type: "char(64)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    certification_record_pk = table.Column<long>(type: "bigint", nullable: true),
                    evaluated_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    evaluated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_gate_results", x => x.gate_result_pk);
                    table.CheckConstraint("CK_omega_gates_gate", "[gate] IN ('G1','G2','G3','G4','G5','G6','G7','G8')");
                    table.CheckConstraint("CK_omega_gates_outcome", "[outcome] IN ('PASS','FAIL','NOT_EVALUATED','BLOCKED')");
                    table.CheckConstraint("CK_omega_gates_pass_has_evidence", "[outcome] <> 'PASS' OR [evidence_root_sha256] IS NOT NULL OR [certification_record_pk] IS NOT NULL");
                    table.ForeignKey(
                        name: "FK_omega_gate_results_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_remediation_work_items",
                schema: "certification",
                columns: table => new
                {
                    work_item_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    failure_ref = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    component = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    root_cause = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    status = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    assignee = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    created_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    updated_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_remediation_work_items", x => x.work_item_pk);
                    table.CheckConstraint("CK_omega_work_root_cause", "[status] = 'OPEN' OR [root_cause] IS NOT NULL");
                    table.CheckConstraint("CK_omega_work_status", "[status] IN ('OPEN','IN_PROGRESS','UNDER_REVIEW','DEPLOYED','VERIFIED','CLOSED')");
                    table.ForeignKey(
                        name: "FK_omega_remediation_work_items_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_seals",
                schema: "certification",
                columns: table => new
                {
                    seal_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    payload = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    payload_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signature = table.Column<string>(type: "nvarchar(max)", maxLength: 4096, nullable: false),
                    algorithm = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signer = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    anchor_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    issued_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    expires_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_seals", x => x.seal_pk);
                    table.CheckConstraint("CK_omega_seals_algorithm", "[algorithm] IN ('RS256','ES256','HS256')");
                    table.CheckConstraint("CK_omega_seals_sha256_length", "LEN([payload_sha256]) = 64");
                    table.CheckConstraint("CK_omega_seals_signer_present", "LEN(LTRIM([signer])) > 0");
                    table.ForeignKey(
                        name: "FK_omega_seals_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_status_history",
                schema: "certification",
                columns: table => new
                {
                    history_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    from_status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    to_status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    reason = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    actor = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    evidence_root_sha256 = table.Column<string>(type: "char(64)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    occurred_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_status_history", x => x.history_pk);
                    table.CheckConstraint("CK_omega_history_actor_present", "LEN(LTRIM([actor])) > 0");
                    table.CheckConstraint("CK_omega_history_from_status", "[from_status] IS NULL OR [from_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED')");
                    table.CheckConstraint("CK_omega_history_to_status", "[to_status] IN ('NOT_DISCOVERED','DISCOVERED','NOT_IMPLEMENTED','PARTIALLY_IMPLEMENTED','IMPLEMENTED_UNVERIFIED','TESTING','REMEDIATION_REQUIRED','DEPLOYMENT_PENDING','DEPLOYED_UNVERIFIED','PRODUCTION_VERIFIED','CERTIFICATION_PENDING','CERTIFIED_PRODUCTION','CERTIFICATION_SUSPENDED','CERTIFICATION_REVOKED','BLOCKED_EXTERNAL_DEPENDENCY','FAILED')");
                    table.ForeignKey(
                        name: "FK_omega_status_history_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "omega_certification_records",
                schema: "certification",
                columns: table => new
                {
                    record_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    decision = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    decided_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    implemented_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    evidence_root_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    seal_pk = table.Column<long>(type: "bigint", nullable: true),
                    reassessment_due = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    decided_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_omega_certification_records", x => x.record_pk);
                    table.CheckConstraint("CK_omega_records_certified_has_seal", "[decision] <> 'CERTIFIED' OR [seal_pk] IS NOT NULL");
                    table.CheckConstraint("CK_omega_records_decision", "[decision] IN ('CERTIFIED','REJECTED','SUSPENDED','REVOKED')");
                    table.CheckConstraint("CK_omega_records_no_self_cert", "[decided_by] <> [implemented_by]");
                    table.CheckConstraint("CK_omega_records_root_length", "LEN([evidence_root_sha256]) = 64");
                    table.ForeignKey(
                        name: "FK_omega_certification_records_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_omega_certification_records_omega_seals_seal_pk",
                        column: x => x.seal_pk,
                        principalSchema: "certification",
                        principalTable: "omega_seals",
                        principalColumn: "seal_pk",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_omega_capabilities_status",
                schema: "certification",
                table: "omega_capabilities",
                columns: new[] { "scope", "current_status" });

            migrationBuilder.CreateIndex(
                name: "UX_omega_capabilities_id",
                schema: "certification",
                table: "omega_capabilities",
                column: "capability_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_omega_certification_records_seal_pk",
                schema: "certification",
                table: "omega_certification_records",
                column: "seal_pk");

            migrationBuilder.CreateIndex(
                name: "IX_omega_records_capability",
                schema: "certification",
                table: "omega_certification_records",
                columns: new[] { "capability_pk", "decided_at" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "UX_omega_assessments_dimension",
                schema: "certification",
                table: "omega_dimension_assessments",
                columns: new[] { "capability_pk", "dimension" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_omega_drift_open",
                schema: "certification",
                table: "omega_drift_signals",
                columns: new[] { "capability_pk", "resolved_at" });

            migrationBuilder.CreateIndex(
                name: "IX_omega_drift_severity",
                schema: "certification",
                table: "omega_drift_signals",
                columns: new[] { "severity", "detected_at" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "IX_omega_evidence_capability",
                schema: "certification",
                table: "omega_evidence_items",
                columns: new[] { "capability_pk", "dimension", "evidence_type" });

            migrationBuilder.CreateIndex(
                name: "IX_omega_evidence_expiry",
                schema: "certification",
                table: "omega_evidence_items",
                column: "expires_at",
                filter: "[expires_at] IS NOT NULL AND [valid] = 1");

            migrationBuilder.CreateIndex(
                name: "UX_omega_gates_gate",
                schema: "certification",
                table: "omega_gate_results",
                columns: new[] { "capability_pk", "gate" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_omega_work_capability",
                schema: "certification",
                table: "omega_remediation_work_items",
                columns: new[] { "capability_pk", "status" });

            migrationBuilder.CreateIndex(
                name: "UX_omega_weights_set_group",
                schema: "certification",
                table: "omega_scorecard_weights",
                columns: new[] { "weight_set", "group" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_omega_seals_capability_pk",
                schema: "certification",
                table: "omega_seals",
                column: "capability_pk");

            migrationBuilder.CreateIndex(
                name: "IX_omega_seals_payload",
                schema: "certification",
                table: "omega_seals",
                column: "payload_sha256");

            migrationBuilder.CreateIndex(
                name: "IX_omega_history_capability",
                schema: "certification",
                table: "omega_status_history",
                columns: new[] { "capability_pk", "occurred_at" },
                descending: new[] { false, true });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "omega_certification_records",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_dimension_assessments",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_drift_signals",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_evidence_items",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_gate_results",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_remediation_work_items",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_scorecard_weights",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_status_history",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_seals",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "omega_capabilities",
                schema: "certification");
        }
    }
}
