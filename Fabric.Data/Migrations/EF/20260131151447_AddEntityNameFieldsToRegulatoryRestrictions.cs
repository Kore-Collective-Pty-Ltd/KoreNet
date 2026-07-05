using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddEntityNameFieldsToRegulatoryRestrictions : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "entity_name",
                table: "regulatory_restrictions",
                type: "character varying(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "reference_entity_name",
                table: "regulatory_restrictions",
                type: "character varying(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "reported_by",
                table: "regulatory_restrictions",
                type: "character varying(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "reporting_entity_name",
                table: "regulatory_restrictions",
                type: "character varying(200)",
                maxLength: 200,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "target_entity_name",
                table: "regulatory_restrictions",
                type: "character varying(200)",
                maxLength: 200,
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "entity_name",
                table: "regulatory_restrictions");

            migrationBuilder.DropColumn(
                name: "reference_entity_name",
                table: "regulatory_restrictions");

            migrationBuilder.DropColumn(
                name: "reported_by",
                table: "regulatory_restrictions");

            migrationBuilder.DropColumn(
                name: "reporting_entity_name",
                table: "regulatory_restrictions");

            migrationBuilder.DropColumn(
                name: "target_entity_name",
                table: "regulatory_restrictions");
        }
    }
}
