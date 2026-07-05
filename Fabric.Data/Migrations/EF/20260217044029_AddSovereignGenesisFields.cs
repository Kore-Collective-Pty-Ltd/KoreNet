using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddSovereignGenesisFields : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "analytics",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "compliance_gates",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "cryptogram_rate_limit",
                table: "asset_network_tokens",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<int>(
                name: "cryptogram_rate_window_minutes",
                table: "asset_network_tokens",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<string>(
                name: "delegation_config",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "emergency_frozen",
                table: "asset_network_tokens",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<DateTime>(
                name: "emergency_frozen_at",
                table: "asset_network_tokens",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "emergency_frozen_reason",
                table: "asset_network_tokens",
                type: "character varying(256)",
                maxLength: 256,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "failover_network",
                table: "asset_network_tokens",
                type: "character varying(64)",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "geographic_restrictions",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "health_score",
                table: "asset_network_tokens",
                type: "numeric",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "lick_signature",
                table: "asset_network_tokens",
                type: "character varying(128)",
                maxLength: 128,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "lifecycle_events",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "migration_history",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "multi_sig_approvals",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "multi_sig_config",
                table: "asset_network_tokens",
                type: "jsonb",
                nullable: true);

            migrationBuilder.AddColumn<bool>(
                name: "multi_sig_required",
                table: "asset_network_tokens",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            migrationBuilder.AddColumn<string>(
                name: "parent_token_id",
                table: "asset_network_tokens",
                type: "character varying(64)",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "renewal_count",
                table: "asset_network_tokens",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            migrationBuilder.AddColumn<DateTime>(
                name: "renewed_at",
                table: "asset_network_tokens",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.AddColumn<decimal>(
                name: "risk_score",
                table: "asset_network_tokens",
                type: "numeric",
                nullable: false,
                defaultValue: 0m);

            migrationBuilder.AddColumn<string>(
                name: "risk_tier",
                table: "asset_network_tokens",
                type: "character varying(32)",
                maxLength: 32,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "sovereign_entity_id",
                table: "asset_network_tokens",
                type: "character varying(64)",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "sovereign_jurisdiction",
                table: "asset_network_tokens",
                type: "character varying(64)",
                maxLength: 64,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "token_tier",
                table: "asset_network_tokens",
                type: "character varying(32)",
                maxLength: 32,
                nullable: true);

            migrationBuilder.AddColumn<int>(
                name: "version",
                table: "asset_network_tokens",
                type: "integer",
                nullable: false,
                defaultValue: 0);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "analytics",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "compliance_gates",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "cryptogram_rate_limit",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "cryptogram_rate_window_minutes",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "delegation_config",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "emergency_frozen",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "emergency_frozen_at",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "emergency_frozen_reason",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "failover_network",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "geographic_restrictions",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "health_score",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "lick_signature",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "lifecycle_events",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "metadata",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "migration_history",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "multi_sig_approvals",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "multi_sig_config",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "multi_sig_required",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "parent_token_id",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "renewal_count",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "renewed_at",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "risk_score",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "risk_tier",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "sovereign_entity_id",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "sovereign_jurisdiction",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "token_tier",
                table: "asset_network_tokens");

            migrationBuilder.DropColumn(
                name: "version",
                table: "asset_network_tokens");
        }
    }
}
