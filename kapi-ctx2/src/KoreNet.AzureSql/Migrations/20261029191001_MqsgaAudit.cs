using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.AzureSql.Migrations
{
    /// <inheritdoc />
    public partial class MqsgaAudit : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "mqsga_engagements",
                schema: "certification",
                columns: table => new
                {
                    engagement_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    engagement_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    auditor = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    implemented_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    scope = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    status = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    opened_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    concluded_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mqsga_engagements", x => x.engagement_pk);
                    table.CheckConstraint("CK_mqsga_engagements_independence", "[auditor] <> [implemented_by]");
                    table.CheckConstraint("CK_mqsga_engagements_status", "[status] IN ('OPEN','IN_REVIEW','CONCLUDED','SUSPENDED')");
                    table.ForeignKey(
                        name: "FK_mqsga_engagements_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateTable(
                name: "mqsga_attestations",
                schema: "certification",
                columns: table => new
                {
                    attestation_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    engagement_pk = table.Column<long>(type: "bigint", nullable: false),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    verdict = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    auditor = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    implemented_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    package = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    package_sha256 = table.Column<string>(type: "char(64)", nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    signature = table.Column<string>(type: "nvarchar(max)", maxLength: 4096, nullable: false),
                    algorithm = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    anchor_reference = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    issued_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    expires_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mqsga_attestations", x => x.attestation_pk);
                    table.CheckConstraint("CK_mqsga_attestations_algorithm", "[algorithm] IN ('RS256','ES256','HS256')");
                    table.CheckConstraint("CK_mqsga_attestations_independence", "[auditor] <> [implemented_by]");
                    table.CheckConstraint("CK_mqsga_attestations_sha256_length", "LEN([package_sha256]) = 64");
                    table.CheckConstraint("CK_mqsga_attestations_verdict", "[verdict] IN ('ASSURED','QUALIFIED','DISCLAIMED','ADVERSE')");
                    table.ForeignKey(
                        name: "FK_mqsga_attestations_mqsga_engagements_engagement_pk",
                        column: x => x.engagement_pk,
                        principalSchema: "certification",
                        principalTable: "mqsga_engagements",
                        principalColumn: "engagement_pk",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_mqsga_attestations_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "mqsga_evidence_reviews",
                schema: "certification",
                columns: table => new
                {
                    review_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    engagement_pk = table.Column<long>(type: "bigint", nullable: false),
                    evidence_pk = table.Column<long>(type: "bigint", nullable: false),
                    outcome = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    reviewer_sha256 = table.Column<string>(type: "char(64)", nullable: true, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    reviewer = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    reviewed_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mqsga_evidence_reviews", x => x.review_pk);
                    table.CheckConstraint("CK_mqsga_reviews_outcome", "[outcome] IN ('VERIFIED','REJECTED','INSUFFICIENT')");
                    table.CheckConstraint("CK_mqsga_reviews_reviewer_present", "LEN(LTRIM([reviewer])) > 0");
                    table.CheckConstraint("CK_mqsga_reviews_sha256_length", "[reviewer_sha256] IS NULL OR LEN([reviewer_sha256]) = 64");
                    table.ForeignKey(
                        name: "FK_mqsga_evidence_reviews_mqsga_engagements_engagement_pk",
                        column: x => x.engagement_pk,
                        principalSchema: "certification",
                        principalTable: "mqsga_engagements",
                        principalColumn: "engagement_pk",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_mqsga_evidence_reviews_omega_evidence_items_evidence_pk",
                        column: x => x.evidence_pk,
                        principalSchema: "certification",
                        principalTable: "omega_evidence_items",
                        principalColumn: "evidence_pk",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "mqsga_findings",
                schema: "certification",
                columns: table => new
                {
                    finding_pk = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    engagement_pk = table.Column<long>(type: "bigint", nullable: false),
                    capability_pk = table.Column<long>(type: "bigint", nullable: false),
                    subject_ref = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    severity = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    status = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS"),
                    title = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: false),
                    detail = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    raised_by = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: false),
                    raised_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false, defaultValueSql: "SYSDATETIMEOFFSET()"),
                    resolved_at = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    resolution = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    correlation_id = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false, collation: "SQL_Latin1_General_CP1_CS_AS")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_mqsga_findings", x => x.finding_pk);
                    table.CheckConstraint("CK_mqsga_findings_resolution_paired", "CASE WHEN [resolved_at] IS NULL THEN 1 ELSE 0 END = CASE WHEN [resolution] IS NULL THEN 0 ELSE 1 END");
                    table.CheckConstraint("CK_mqsga_findings_severity", "[severity] IN ('BLOCKER','HIGH','MEDIUM','LOW','OBSERVATION')");
                    table.CheckConstraint("CK_mqsga_findings_status", "[status] IN ('OPEN','ACKNOWLEDGED','REMEDIATED','WAIVED')");
                    table.ForeignKey(
                        name: "FK_mqsga_findings_mqsga_engagements_engagement_pk",
                        column: x => x.engagement_pk,
                        principalSchema: "certification",
                        principalTable: "mqsga_engagements",
                        principalColumn: "engagement_pk",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_mqsga_findings_omega_capabilities_capability_pk",
                        column: x => x.capability_pk,
                        principalSchema: "certification",
                        principalTable: "omega_capabilities",
                        principalColumn: "capability_pk",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_attestations_capability",
                schema: "certification",
                table: "mqsga_attestations",
                columns: new[] { "capability_pk", "issued_at" },
                descending: new[] { false, true });

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_attestations_engagement_pk",
                schema: "certification",
                table: "mqsga_attestations",
                column: "engagement_pk");

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_engagements_capability",
                schema: "certification",
                table: "mqsga_engagements",
                columns: new[] { "capability_pk", "status" });

            migrationBuilder.CreateIndex(
                name: "UX_mqsga_engagements_id",
                schema: "certification",
                table: "mqsga_engagements",
                column: "engagement_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_evidence_reviews_evidence_pk",
                schema: "certification",
                table: "mqsga_evidence_reviews",
                column: "evidence_pk");

            migrationBuilder.CreateIndex(
                name: "UX_mqsga_reviews_evidence",
                schema: "certification",
                table: "mqsga_evidence_reviews",
                columns: new[] { "engagement_pk", "evidence_pk" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_findings_engagement_pk",
                schema: "certification",
                table: "mqsga_findings",
                column: "engagement_pk");

            migrationBuilder.CreateIndex(
                name: "IX_mqsga_findings_open",
                schema: "certification",
                table: "mqsga_findings",
                columns: new[] { "capability_pk", "status" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "mqsga_attestations",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "mqsga_evidence_reviews",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "mqsga_findings",
                schema: "certification");

            migrationBuilder.DropTable(
                name: "mqsga_engagements",
                schema: "certification");
        }
    }
}
