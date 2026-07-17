using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class SyncPendingOnboardingAndTokenEntities : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "reconciliation");

            migrationBuilder.CreateTable(
                name: "asset_network_tokens",
                columns: table => new
                {
                    network_token_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    asset_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    token_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    token_state = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    token_reference = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    token_requestor_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    token_requestor_name = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    domain_restrictions = table.Column<string>(type: "jsonb", nullable: true),
                    network = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    network_token_suffix = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    cryptogram_config = table.Column<string>(type: "jsonb", nullable: true),
                    provisioned_by = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    correlation_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    evidence_hash = table.Column<string>(type: "text", nullable: true),
                    last_cryptogram_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    cryptogram_count = table.Column<int>(type: "integer", nullable: false),
                    suspended_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    suspension_reason = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    resumed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deleted_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    deletion_reason = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    provisioned_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    audit_hash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_asset_network_tokens", x => x.network_token_id);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_cross_integration_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    TargetService = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Operation = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    RequestPayload = table.Column<string>(type: "jsonb", nullable: true),
                    ResponsePayload = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_cross_integration_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_onboarding_cross_integration_events_bank_applications_~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_lick_signatures",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    LickVariant = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    SignedData = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    AuthorizedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    OperationId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    KeyDomain = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValidatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_lick_signatures", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_onboarding_lick_signatures_bank_applications_Applicati~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_monitoring_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Message = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    MetricsData = table.Column<string>(type: "jsonb", nullable: true),
                    Source = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    AlertSent = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_monitoring_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_orchestration_steps",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    WorkflowId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    StepName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    StepOrder = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    StepData = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_orchestration_steps", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_onboarding_orchestration_steps_bank_applications_Appli~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_uv_checks",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    UvVariant = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Details = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    RiskContribution = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DataSource = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CheckedBy = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CheckedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_uv_checks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_onboarding_uv_checks_bank_applications_ApplicationId",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "bank_onboarding_validation_gates",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    GateName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    CheckResults = table.Column<string>(type: "jsonb", nullable: true),
                    TotalChecks = table.Column<int>(type: "integer", nullable: false),
                    PassedChecks = table.Column<int>(type: "integer", nullable: false),
                    FailedChecks = table.Column<int>(type: "integer", nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bank_onboarding_validation_gates", x => x.Id);
                    table.ForeignKey(
                        name: "FK_bank_onboarding_validation_gates_bank_applications_Applicat~",
                        column: x => x.ApplicationId,
                        principalTable: "bank_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_cross_integration_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    TargetService = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Operation = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    RequestPayload = table.Column<string>(type: "jsonb", nullable: true),
                    ResponsePayload = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_cross_integration_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_lick_signatures",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    LickVariant = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    SignedData = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    AuthorizedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ApprovalChain = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    OperationId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    KeyDomain = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    DualControlRequired = table.Column<bool>(type: "boolean", nullable: false),
                    GovernmentApprover = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    RoyalApprover = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValidatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_lick_signatures", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_monitoring_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Message = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    MetricsData = table.Column<string>(type: "jsonb", nullable: true),
                    Source = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    AlertSent = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_monitoring_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_orchestration_steps",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    WorkflowId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    StepName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    StepOrder = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    StepData = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_orchestration_steps", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_uv_checks",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    UvVariant = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Details = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    RiskContribution = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DataSource = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CheckedBy = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    CheckedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_uv_checks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "nation_onboarding_validation_gates",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    GateName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    CheckResults = table.Column<string>(type: "jsonb", nullable: true),
                    TotalChecks = table.Column<int>(type: "integer", nullable: false),
                    PassedChecks = table.Column<int>(type: "integer", nullable: false),
                    FailedChecks = table.Column<int>(type: "integer", nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_nation_onboarding_validation_gates", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "partner_cross_integration_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    TargetService = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Operation = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    RequestPayload = table.Column<string>(type: "jsonb", nullable: true),
                    ResponsePayload = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    RetryCount = table.Column<int>(type: "integer", nullable: false),
                    InitiatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_cross_integration_events", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_cross_integration_events_partner_applications_Appli~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_lick_signatures",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    LickVariant = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    SignedData = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    AuthorizedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    OperationId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    KeyDomain = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    GeneratedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValidatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    RevokedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_lick_signatures", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_lick_signatures_partner_applications_ApplicationId",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_monitoring_events",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    EventType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Severity = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Message = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    MetricsData = table.Column<string>(type: "jsonb", nullable: true),
                    Source = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    AlertSent = table.Column<bool>(type: "boolean", nullable: false),
                    OccurredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_monitoring_events", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "partner_orchestration_steps",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    WorkflowId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    StepName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    StepOrder = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    StepData = table.Column<string>(type: "jsonb", nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    StartedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CompletedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_orchestration_steps", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_orchestration_steps_partner_applications_Applicatio~",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_uv_checks",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    UvVariant = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Details = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true),
                    RiskContribution = table.Column<decimal>(type: "numeric(5,2)", nullable: false),
                    DataSource = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    CheckedBy = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CheckedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_uv_checks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_uv_checks_partner_applications_ApplicationId",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "partner_validation_gates",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    ApplicationId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    PartnerId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    GateName = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    Result = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    CheckResults = table.Column<string>(type: "jsonb", nullable: true),
                    TotalChecks = table.Column<int>(type: "integer", nullable: false),
                    PassedChecks = table.Column<int>(type: "integer", nullable: false),
                    FailedChecks = table.Column<int>(type: "integer", nullable: false),
                    ExecutedBy = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Platform = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_partner_validation_gates", x => x.Id);
                    table.ForeignKey(
                        name: "FK_partner_validation_gates_partner_applications_ApplicationId",
                        column: x => x.ApplicationId,
                        principalTable: "partner_applications",
                        principalColumn: "ApplicationId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "sa_reconciliation_runs",
                schema: "reconciliation",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    directive_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    correlation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    requested_by = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    extraction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    reconciliation_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    enforcement_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    clarification_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    evidence_pack_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    total_transactions = table.Column<int>(type: "integer", nullable: false),
                    total_reconciled = table.Column<int>(type: "integer", nullable: false),
                    total_enforced = table.Column<int>(type: "integer", nullable: false),
                    total_compliance_held = table.Column<int>(type: "integer", nullable: false),
                    total_spendable = table.Column<int>(type: "integer", nullable: false),
                    all_phases_succeeded = table.Column<bool>(type: "boolean", nullable: false),
                    evidence_hash = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    lick_signature = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    result_json = table.Column<string>(type: "jsonb", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    completed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sa_reconciliation_runs", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bank_onboarding_cross_integration_events_ApplicationId",
                table: "bank_onboarding_cross_integration_events",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_onboarding_lick_signatures_ApplicationId",
                table: "bank_onboarding_lick_signatures",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_onboarding_orchestration_steps_ApplicationId",
                table: "bank_onboarding_orchestration_steps",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_onboarding_uv_checks_ApplicationId",
                table: "bank_onboarding_uv_checks",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_bank_onboarding_validation_gates_ApplicationId",
                table: "bank_onboarding_validation_gates",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_cross_integration_events_ApplicationId",
                table: "partner_cross_integration_events",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_lick_signatures_ApplicationId",
                table: "partner_lick_signatures",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_orchestration_steps_ApplicationId",
                table: "partner_orchestration_steps",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_uv_checks_ApplicationId",
                table: "partner_uv_checks",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_partner_validation_gates_ApplicationId",
                table: "partner_validation_gates",
                column: "ApplicationId");

            migrationBuilder.CreateIndex(
                name: "IX_sa_reconciliation_runs_created_at",
                schema: "reconciliation",
                table: "sa_reconciliation_runs",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_sa_reconciliation_runs_directive_id",
                schema: "reconciliation",
                table: "sa_reconciliation_runs",
                column: "directive_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_sa_reconciliation_runs_status",
                schema: "reconciliation",
                table: "sa_reconciliation_runs",
                column: "status");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "asset_network_tokens");

            migrationBuilder.DropTable(
                name: "bank_onboarding_cross_integration_events");

            migrationBuilder.DropTable(
                name: "bank_onboarding_lick_signatures");

            migrationBuilder.DropTable(
                name: "bank_onboarding_monitoring_events");

            migrationBuilder.DropTable(
                name: "bank_onboarding_orchestration_steps");

            migrationBuilder.DropTable(
                name: "bank_onboarding_uv_checks");

            migrationBuilder.DropTable(
                name: "bank_onboarding_validation_gates");

            migrationBuilder.DropTable(
                name: "nation_onboarding_cross_integration_events");

            migrationBuilder.DropTable(
                name: "nation_onboarding_lick_signatures");

            migrationBuilder.DropTable(
                name: "nation_onboarding_monitoring_events");

            migrationBuilder.DropTable(
                name: "nation_onboarding_orchestration_steps");

            migrationBuilder.DropTable(
                name: "nation_onboarding_uv_checks");

            migrationBuilder.DropTable(
                name: "nation_onboarding_validation_gates");

            migrationBuilder.DropTable(
                name: "partner_cross_integration_events");

            migrationBuilder.DropTable(
                name: "partner_lick_signatures");

            migrationBuilder.DropTable(
                name: "partner_monitoring_events");

            migrationBuilder.DropTable(
                name: "partner_orchestration_steps");

            migrationBuilder.DropTable(
                name: "partner_uv_checks");

            migrationBuilder.DropTable(
                name: "partner_validation_gates");

            migrationBuilder.DropTable(
                name: "sa_reconciliation_runs",
                schema: "reconciliation");
        }
    }
}
