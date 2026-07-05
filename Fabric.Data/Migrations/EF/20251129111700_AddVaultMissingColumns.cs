using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddVaultMissingColumns : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Add OwnerId column
            migrationBuilder.AddColumn<string>(
                name: "OwnerId",
                table: "Vaults",
                type: "text",
                nullable: false,
                defaultValue: "");

            // Add OrganizationType column
            migrationBuilder.AddColumn<int>(
                name: "OrganizationType",
                table: "Vaults",
                type: "integer",
                nullable: false,
                defaultValue: 0);

            // Add EnableInfinityFeatures column
            migrationBuilder.AddColumn<bool>(
                name: "EnableInfinityFeatures",
                table: "Vaults",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            // Add EnableDrawdownManagement column
            migrationBuilder.AddColumn<bool>(
                name: "EnableDrawdownManagement",
                table: "Vaults",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            // Add EnableImmediateSettlement column
            migrationBuilder.AddColumn<bool>(
                name: "EnableImmediateSettlement",
                table: "Vaults",
                type: "boolean",
                nullable: false,
                defaultValue: false);

            // Add Custodian column (this is the one causing the API error)
            migrationBuilder.AddColumn<string>(
                name: "Custodian",
                table: "Vaults",
                type: "text",
                nullable: false,
                defaultValue: "");

            // Add IntegrationTags column
            migrationBuilder.AddColumn<string[]>(
                name: "IntegrationTags",
                table: "Vaults",
                type: "text[]",
                nullable: false,
                defaultValue: Array.Empty<string>());
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "OwnerId",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "OrganizationType",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "EnableInfinityFeatures",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "EnableDrawdownManagement",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "EnableImmediateSettlement",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "Custodian",
                table: "Vaults");

            migrationBuilder.DropColumn(
                name: "IntegrationTags",
                table: "Vaults");
        }
    }
}
