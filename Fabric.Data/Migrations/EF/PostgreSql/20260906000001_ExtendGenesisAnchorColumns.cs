using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class ExtendGenesisAnchorColumns : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "genesis_hash",
                table: "genesis_anchors",
                type: "character varying(128)",
                maxLength: 128,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "merkle_root",
                table: "genesis_anchors",
                type: "character varying(128)",
                maxLength: 128,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "ruleset_checksum",
                table: "genesis_anchors",
                type: "character varying(128)",
                maxLength: 128,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<DateTime>(
                name: "created_at_utc",
                table: "genesis_anchors",
                type: "timestamp with time zone",
                nullable: false,
                defaultValueSql: "now()");

            migrationBuilder.AddColumn<string>(
                name: "created_by",
                table: "genesis_anchors",
                type: "character varying(256)",
                maxLength: 256,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<int>(
                name: "kore_id_count",
                table: "genesis_anchors",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<int>(
                name: "vault_count",
                table: "genesis_anchors",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<decimal>(
                name: "total_opening_balance",
                table: "genesis_anchors",
                type: "numeric(28,8)",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "opening_balance_currency",
                table: "genesis_anchors",
                type: "character varying(8)",
                maxLength: 8,
                nullable: false,
                defaultValue: "USD");

            migrationBuilder.AddColumn<string>(
                name: "previous_epoch_id",
                table: "genesis_anchors",
                type: "character varying(64)",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "previous_genesis_hash",
                table: "genesis_anchors",
                type: "character varying(128)",
                maxLength: 128,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "lick_signature",
                table: "genesis_anchors",
                type: "character varying(512)",
                maxLength: 512,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "lick_timestamp",
                table: "genesis_anchors",
                type: "character varying(32)",
                maxLength: 32,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AlterColumn<string>(
                name: "anchor_json",
                table: "genesis_anchors",
                type: "text",
                nullable: false,
                defaultValue: "{}",
                oldClrType: typeof(string),
                oldType: "text");

            migrationBuilder.CreateIndex(
                name: "IX_genesis_anchors_genesis_hash",
                table: "genesis_anchors",
                column: "genesis_hash");

            migrationBuilder.CreateIndex(
                name: "IX_genesis_anchors_previous_epoch_id",
                table: "genesis_anchors",
                column: "previous_epoch_id");

            migrationBuilder.AddColumn<string>(
                name: "audit_id",
                table: "genesis_audit_logs",
                type: "character varying(64)",
                maxLength: 64,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "operation_type",
                table: "genesis_audit_logs",
                type: "character varying(64)",
                maxLength: 64,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "operator_id",
                table: "genesis_audit_logs",
                type: "character varying(256)",
                maxLength: 256,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "hash",
                table: "genesis_audit_logs",
                type: "character varying(128)",
                maxLength: 128,
                nullable: false,
                defaultValue: "");

            migrationBuilder.AddColumn<string>(
                name: "previous_audit_hash",
                table: "genesis_audit_logs",
                type: "character varying(128)",
                maxLength: 128,
                nullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "entry_json",
                table: "genesis_audit_logs",
                type: "text",
                nullable: false,
                defaultValue: "{}",
                oldClrType: typeof(string),
                oldType: "text");

            migrationBuilder.CreateIndex(
                name: "IX_genesis_audit_logs_audit_id",
                table: "genesis_audit_logs",
                column: "audit_id");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_genesis_audit_logs_audit_id",
                table: "genesis_audit_logs");

            migrationBuilder.DropColumn(name: "previous_audit_hash", table: "genesis_audit_logs");
            migrationBuilder.DropColumn(name: "hash", table: "genesis_audit_logs");
            migrationBuilder.DropColumn(name: "operator_id", table: "genesis_audit_logs");
            migrationBuilder.DropColumn(name: "operation_type", table: "genesis_audit_logs");
            migrationBuilder.DropColumn(name: "audit_id", table: "genesis_audit_logs");

            migrationBuilder.DropIndex(
                name: "IX_genesis_anchors_previous_epoch_id",
                table: "genesis_anchors");

            migrationBuilder.DropIndex(
                name: "IX_genesis_anchors_genesis_hash",
                table: "genesis_anchors");

            migrationBuilder.DropColumn(name: "lick_timestamp", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "lick_signature", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "previous_genesis_hash", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "previous_epoch_id", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "opening_balance_currency", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "total_opening_balance", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "vault_count", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "kore_id_count", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "created_by", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "created_at_utc", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "ruleset_checksum", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "merkle_root", table: "genesis_anchors");
            migrationBuilder.DropColumn(name: "genesis_hash", table: "genesis_anchors");
        }
    }
}
