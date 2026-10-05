using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// VaultReservationV2 — bank-grade two-phase reservation protocol.
    ///
    /// Changes:
    ///   1. Extends TreasuryReservations with idempotency, TTL, and structured status columns.
    ///   2. Backfills legacy status values to new UPPERCASE canonical values.
    ///   3. Adds indexes required by the PrepareReservation hot path.
    ///   4. Creates VaultBalances — split available/reserved balance table with a
    ///      non-negative check constraint. Seeded from VaultRecord.Balance on first prepare.
    /// </summary>
    public partial class VaultReservationV2 : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // ── 1. Add new columns to TreasuryReservations ────────────────────────

            // Status column: widen from varchar(50) to varchar(20) with canonical values
            // First rename old column, migrate data, then rename back
            migrationBuilder.Sql(@"ALTER TABLE ""TreasuryReservations"" ALTER COLUMN ""Status"" TYPE character varying(20)");

            // Backfill legacy status strings to new UPPERCASE canonical values
            migrationBuilder.Sql(@"
                UPDATE ""TreasuryReservations"" SET ""Status"" =
                    CASE
                        WHEN LOWER(""Status"") IN ('reserved', 'pending')              THEN 'RESERVED'
                        WHEN LOWER(""Status"") IN ('committed', 'completed')           THEN 'COMMITTED'
                        WHEN LOWER(""Status"") IN ('rolled_back', 'released')          THEN 'RELEASED'
                        WHEN LOWER(""Status"") IN ('expired')                          THEN 'EXPIRED'
                        ELSE 'EXPIRED'
                    END
                WHERE ""Status"" NOT IN ('RESERVED','COMMITTED','RELEASED','EXPIRED')");

            // IdempotencyKey — backfill from ReservationId for existing rows
            migrationBuilder.AddColumn<string>(
                name: "IdempotencyKey",
                table: "TreasuryReservations",
                type: "character varying(300)",
                maxLength: 300,
                nullable: false,
                defaultValue: "");

            migrationBuilder.Sql(@"UPDATE ""TreasuryReservations"" SET ""IdempotencyKey"" = ""ReservationId"" WHERE ""IdempotencyKey"" = ''");

            // RequestHash — mark legacy rows as 'legacy-migration'
            migrationBuilder.AddColumn<string>(
                name: "RequestHash",
                table: "TreasuryReservations",
                type: "character varying(128)",
                maxLength: 128,
                nullable: false,
                defaultValue: "legacy-migration");

            // ExpiresAt — existing rows treated as already expired (safe default)
            migrationBuilder.AddColumn<DateTime>(
                name: "ExpiresAt",
                table: "TreasuryReservations",
                type: "timestamp with time zone",
                nullable: false,
                defaultValueSql: "NOW()");

            migrationBuilder.AddColumn<DateTime>(
                name: "CommittedAt",
                table: "TreasuryReservations",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "ReleasedAt",
                table: "TreasuryReservations",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "CorrelationId",
                table: "TreasuryReservations",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // ── 2. Unique index on IdempotencyKey (deduplication gate) ───────────
            migrationBuilder.CreateIndex(
                name: "IX_TreasuryReservations_IdempotencyKey",
                table: "TreasuryReservations",
                column: "IdempotencyKey",
                unique: true);

            // ── 3. Composite indexes for hot-path queries ────────────────────────
            migrationBuilder.CreateIndex(
                name: "IX_TreasuryReservations_VaultId_Status_ExpiresAt",
                table: "TreasuryReservations",
                columns: new[] { "VaultId", "Status", "ExpiresAt" });

            migrationBuilder.CreateIndex(
                name: "IX_TreasuryReservations_VaultId_CreatedAt",
                table: "TreasuryReservations",
                columns: new[] { "VaultId", "CreatedAt" });

            // ── 4. VaultBalances table ────────────────────────────────────────────
            migrationBuilder.CreateTable(
                name: "VaultBalances",
                columns: table => new
                {
                    VaultId          = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    Currency         = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    AvailableBalance = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    ReservedBalance  = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    UpdatedAt        = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_VaultBalances", x => x.VaultId);
                    table.CheckConstraint(
                        "CK_VaultBalances_NonNegative",
                        "\"AvailableBalance\" >= 0 AND \"ReservedBalance\" >= 0");
                });

            // Seed VaultBalances from existing VaultRecord rows (available = Balance, reserved = 0)
            migrationBuilder.Sql(@"
                INSERT INTO ""VaultBalances"" (""VaultId"", ""Currency"", ""AvailableBalance"", ""ReservedBalance"", ""UpdatedAt"")
                SELECT ""Id"",
                       ""Currency"",
                       GREATEST(CAST(""Balance"" AS numeric(18,2)), 0),
                       0,
                       NOW()
                FROM ""Vaults""
                ON CONFLICT (""VaultId"") DO NOTHING");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "VaultBalances");

            migrationBuilder.DropIndex(name: "IX_TreasuryReservations_IdempotencyKey",             table: "TreasuryReservations");
            migrationBuilder.DropIndex(name: "IX_TreasuryReservations_VaultId_Status_ExpiresAt",   table: "TreasuryReservations");
            migrationBuilder.DropIndex(name: "IX_TreasuryReservations_VaultId_CreatedAt",          table: "TreasuryReservations");

            migrationBuilder.DropColumn(name: "IdempotencyKey", table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "RequestHash",    table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "ExpiresAt",      table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "CommittedAt",    table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "ReleasedAt",     table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "CorrelationId",  table: "TreasuryReservations");

            migrationBuilder.Sql(@"ALTER TABLE ""TreasuryReservations"" ALTER COLUMN ""Status"" TYPE character varying(50)");
        }
    }
}
