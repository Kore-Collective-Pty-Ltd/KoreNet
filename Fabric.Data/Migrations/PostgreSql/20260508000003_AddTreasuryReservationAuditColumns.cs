using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// AddTreasuryReservationAuditColumns — hot-fix migration for columns present in the
    /// TreasuryReservation entity model but absent from the live korenet_fabric schema.
    ///
    /// Root cause: VaultReservationV2 (20260507000001) added the two-phase reservation
    /// protocol columns (IdempotencyKey, RequestHash, ExpiresAt, etc.) but the entity
    /// model was simultaneously extended with audit / legacy-compatibility columns
    /// (InitiatedBy, Purpose, Reference, ReservedAt, CompletedAt, Metadata) that were
    /// never materialised as a migration.  Any EF query that SELECTs all mapped columns
    /// (e.g. the idempotency-key fast-path check in PrepareReservationAsync) therefore
    /// threw Npgsql 42703: column "InitiatedBy" does not exist, surfacing as HTTP 500.
    ///
    /// Applied live as a hotfix via asyncpg exec on 2026-05-08.
    /// This migration records the change for EF's migration history table.
    /// </summary>
    public partial class AddTreasuryReservationAuditColumns : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Purpose — short human-readable label for the reservation intent.
            migrationBuilder.AddColumn<string>(
                name: "Purpose",
                table: "TreasuryReservations",
                type: "character varying(200)",
                maxLength: 200,
                nullable: false,
                defaultValue: "");

            // Reference — optional external reference number / instruction reference.
            migrationBuilder.AddColumn<string>(
                name: "Reference",
                table: "TreasuryReservations",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // InitiatedBy — identity of the caller that created the reservation.
            migrationBuilder.AddColumn<string>(
                name: "InitiatedBy",
                table: "TreasuryReservations",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // ReservedAt — legacy alias for CreatedAt kept for old row compatibility.
            migrationBuilder.AddColumn<DateTime>(
                name: "ReservedAt",
                table: "TreasuryReservations",
                type: "timestamp with time zone",
                nullable: true);

            // CompletedAt — legacy alias for CommittedAt/ReleasedAt kept for old rows.
            migrationBuilder.AddColumn<DateTime>(
                name: "CompletedAt",
                table: "TreasuryReservations",
                type: "timestamp with time zone",
                nullable: true);

            // Metadata — free-form JSON bag for caller-supplied context.
            migrationBuilder.AddColumn<string>(
                name: "Metadata",
                table: "TreasuryReservations",
                type: "text",
                nullable: true);
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(name: "Purpose",     table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "Reference",   table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "InitiatedBy", table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "ReservedAt",  table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "CompletedAt", table: "TreasuryReservations");
            migrationBuilder.DropColumn(name: "Metadata",    table: "TreasuryReservations");
        }
    }
}
