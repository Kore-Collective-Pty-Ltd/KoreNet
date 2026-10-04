using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.Data.Migrations.PostgreSql
{
    /// <inheritdoc />
    public partial class AddGlobalBankStructures : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "GlobalBankStructures",
                schema: "ledger",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false, defaultValueSql: "gen_random_uuid()"),
                    InstitutionId = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    InstitutionName = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    SwiftBic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    Country = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    Region = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    PrimaryCurrency = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    EntityType = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    EntityCategory = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntityStatus = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false, defaultValue: "ACTIVE"),
                    EntityValue = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    DeploymentId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    MergeId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    LickSignature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    MetadataJson = table.Column<string>(type: "text", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false, defaultValueSql: "now()"),
                    CreatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UpdatedBy = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_GlobalBankStructures", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_InstitutionId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "InstitutionId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_SwiftBic",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "SwiftBic");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityType",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityType");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityCategory",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityCategory");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_EntityStatus",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "EntityStatus");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_Country",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "Country");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_PrimaryCurrency",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "PrimaryCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_DeploymentId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "DeploymentId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_MergeId",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "MergeId");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_CreatedAt",
                schema: "ledger",
                table: "GlobalBankStructures",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_GlobalBankStructures_InstitutionId_EntityCategory",
                schema: "ledger",
                table: "GlobalBankStructures",
                columns: new[] { "InstitutionId", "EntityCategory" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "GlobalBankStructures",
                schema: "ledger");
        }
    }
}
