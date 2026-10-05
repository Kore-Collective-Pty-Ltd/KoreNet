using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddMovementOrchestratorFieldsToTransfers : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // UETR — RFC4122 UUID v4 assigned before SWIFT dispatch
            migrationBuilder.AddColumn<string>(
                name: "Uetr",
                table: "TreasuryTransfers",
                type: "character varying(36)",
                maxLength: 36,
                nullable: true);

            // FailedAt — timestamp of terminal failure
            migrationBuilder.AddColumn<DateTime>(
                name: "FailedAt",
                table: "TreasuryTransfers",
                type: "timestamp with time zone",
                nullable: true);

            // LastError — full error detail on DLQ transition
            migrationBuilder.AddColumn<string>(
                name: "LastError",
                table: "TreasuryTransfers",
                type: "text",
                nullable: true);

            // AttemptCount — number of dispatch attempts
            migrationBuilder.AddColumn<int>(
                name: "AttemptCount",
                table: "TreasuryTransfers",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            // ProcessingLeaseUntil — row-level orchestrator lease
            migrationBuilder.AddColumn<DateTime>(
                name: "ProcessingLeaseUntil",
                table: "TreasuryTransfers",
                type: "timestamp with time zone",
                nullable: true);

            // MovementStatus — orchestrator state machine: PENDING | PROCESSING | DISPATCHED | DLQ
            migrationBuilder.AddColumn<string>(
                name: "MovementStatus",
                table: "TreasuryTransfers",
                type: "character varying(20)",
                maxLength: 20,
                nullable: true);

            // Seed existing PENDING rows (Status='processing' and no real ProviderReference)
            migrationBuilder.Sql(
                """
                UPDATE "TreasuryTransfers"
                SET "MovementStatus" = 'PENDING', "AttemptCount" = 0
                WHERE "MovementStatus" IS NULL
                  AND ("ProviderReference" IS NULL OR "ProviderReference" LIKE 'DEVIN-%');
                """);

            // Rows that already succeeded with real UETRs (non-DEVIN) stay as-is but get DISPATCHED
            migrationBuilder.Sql(
                """
                UPDATE "TreasuryTransfers"
                SET "MovementStatus" = 'DISPATCHED'
                WHERE "MovementStatus" IS NULL
                  AND "ProviderReference" IS NOT NULL
                  AND "ProviderReference" NOT LIKE 'DEVIN-%';
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(name: "MovementStatus",         table: "TreasuryTransfers");
            migrationBuilder.DropColumn(name: "ProcessingLeaseUntil",   table: "TreasuryTransfers");
            migrationBuilder.DropColumn(name: "AttemptCount",           table: "TreasuryTransfers");
            migrationBuilder.DropColumn(name: "LastError",              table: "TreasuryTransfers");
            migrationBuilder.DropColumn(name: "FailedAt",               table: "TreasuryTransfers");
            migrationBuilder.DropColumn(name: "Uetr",                   table: "TreasuryTransfers");
        }
    }
}
