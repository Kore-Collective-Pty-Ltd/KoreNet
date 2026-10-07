using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Block07.Module.Migrations
{
    /// <inheritdoc />
    public partial class SqlServerBaseline : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "block07");

            migrationBuilder.CreateTable(
                name: "extinguishments",
                schema: "block07",
                columns: table => new
                {
                    RecordId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    RequestId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ObligationId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ObligationHolder = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ObligationDebtor = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExtinguishedAmount = table.Column<decimal>(type: "decimal(38,18)", precision: 38, scale: 18, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExtinguishmentMethod = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SettlementProofRef = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    TreatyRef = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AuditHash = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    CorrelationId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ExtinguishedAt = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    PostgresRef = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_extinguishments", x => x.RecordId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_extinguishments_AuditHash",
                schema: "block07",
                table: "extinguishments",
                column: "AuditHash");

            migrationBuilder.CreateIndex(
                name: "IX_extinguishments_ExtinguishedAt",
                schema: "block07",
                table: "extinguishments",
                column: "ExtinguishedAt");

            migrationBuilder.CreateIndex(
                name: "IX_extinguishments_ObligationId",
                schema: "block07",
                table: "extinguishments",
                column: "ObligationId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "extinguishments",
                schema: "block07");
        }
    }
}
