using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class SovereignProductEntitlements : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "ProductEntitlements",
                schema: "fabric",
                columns: table => new
                {
                    EntitlementId = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    PersonSovereignId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    ProductCode = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    ProductSovereignId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    IssuerSovereignId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    ExternalRef = table.Column<string>(type: "nvarchar(256)", maxLength: 256, nullable: true),
                    EntitlementDetail = table.Column<string>(type: "nvarchar(512)", maxLength: 512, nullable: true),
                    TreatyId = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    RegisteredAt = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    ExpiresAt = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    Status = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProductEntitlements", x => x.EntitlementId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ProductEntitlements_PersonSovereignId_ProductCode_ProductSovereignId",
                schema: "fabric",
                table: "ProductEntitlements",
                columns: new[] { "PersonSovereignId", "ProductCode", "ProductSovereignId" });

            migrationBuilder.CreateIndex(
                name: "IX_ProductEntitlements_ProductCode_Status",
                schema: "fabric",
                table: "ProductEntitlements",
                columns: new[] { "ProductCode", "Status" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ProductEntitlements",
                schema: "fabric");
        }
    }
}
