using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Sentinel.LedgerFinality.Migrations
{
    /// <inheritdoc />
    public partial class SyncAllPendingModelChanges : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "violation_events");

            migrationBuilder.DropColumn(
                name: "CreatedAt",
                schema: "ledger_finality",
                table: "state_transitions");

            migrationBuilder.DropColumn(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "replay_settlement_records");

            migrationBuilder.DropColumn(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "pattern_exposure_reports");

            migrationBuilder.DropColumn(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "narrative_locks");

            migrationBuilder.DropColumn(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "auto_action_logs");

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "transactions",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "spendability_tests",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);

            migrationBuilder.AlterColumn<long>(
                name: "TestAmountMinorUnits",
                schema: "ledger_finality",
                table: "spendability_tests",
                type: "bigint",
                nullable: true,
                oldClrType: typeof(long),
                oldType: "bigint");

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "regulator_bundles",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "posting_attestations",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);

            migrationBuilder.Sql(
                @"ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN ""TimeOfDayStart"" TYPE interval USING (make_interval(mins => ""TimeOfDayStart""));");

            migrationBuilder.Sql(
                @"ALTER TABLE ledger_finality.pattern_trackers ALTER COLUMN ""TimeOfDayEnd"" TYPE interval USING (make_interval(mins => ""TimeOfDayEnd""));");

            migrationBuilder.AlterColumn<double>(
                name: "MinDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "double precision",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<double>(
                name: "MaxDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "double precision",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<int>(
                name: "ConfidenceScore",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "integer",
                nullable: false,
                oldClrType: typeof(double),
                oldType: "double precision");

            migrationBuilder.AlterColumn<double>(
                name: "AverageDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "double precision",
                nullable: true,
                oldClrType: typeof(double),
                oldType: "double precision");

            migrationBuilder.AlterColumn<int>(
                name: "DriftScore",
                schema: "ledger_finality",
                table: "narrative_locks",
                type: "integer",
                nullable: true,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "hard_sla_clock_entries",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified),
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone",
                oldNullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "violation_events",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "transactions",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AddColumn<DateTime>(
                name: "CreatedAt",
                schema: "ledger_finality",
                table: "state_transitions",
                type: "timestamp with time zone",
                nullable: false,
                defaultValue: new DateTime(1, 1, 1, 0, 0, 0, 0, DateTimeKind.Unspecified));

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "spendability_tests",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AlterColumn<long>(
                name: "TestAmountMinorUnits",
                schema: "ledger_finality",
                table: "spendability_tests",
                type: "bigint",
                nullable: false,
                defaultValue: 0L,
                oldClrType: typeof(long),
                oldType: "bigint",
                oldNullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "replay_settlement_records",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "regulator_bundles",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "posting_attestations",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AlterColumn<int>(
                name: "TimeOfDayStart",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "integer",
                nullable: true,
                oldClrType: typeof(TimeSpan),
                oldType: "interval",
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "TimeOfDayEnd",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "integer",
                nullable: true,
                oldClrType: typeof(TimeSpan),
                oldType: "interval",
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "MinDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "integer",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(double),
                oldType: "double precision",
                oldNullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "MaxDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "integer",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(double),
                oldType: "double precision",
                oldNullable: true);

            migrationBuilder.AlterColumn<double>(
                name: "ConfidenceScore",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "double precision",
                nullable: false,
                oldClrType: typeof(int),
                oldType: "integer");

            migrationBuilder.AlterColumn<double>(
                name: "AverageDelayMinutes",
                schema: "ledger_finality",
                table: "pattern_trackers",
                type: "double precision",
                nullable: false,
                defaultValue: 0.0,
                oldClrType: typeof(double),
                oldType: "double precision",
                oldNullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "pattern_exposure_reports",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AlterColumn<int>(
                name: "DriftScore",
                schema: "ledger_finality",
                table: "narrative_locks",
                type: "integer",
                nullable: false,
                defaultValue: 0,
                oldClrType: typeof(int),
                oldType: "integer",
                oldNullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "narrative_locks",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AlterColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "hard_sla_clock_entries",
                type: "timestamp with time zone",
                nullable: true,
                oldClrType: typeof(DateTime),
                oldType: "timestamp with time zone");

            migrationBuilder.AddColumn<DateTime>(
                name: "UpdatedAt",
                schema: "ledger_finality",
                table: "auto_action_logs",
                type: "timestamp with time zone",
                nullable: true);
        }
    }
}
