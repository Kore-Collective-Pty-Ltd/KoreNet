using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FX.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialFXSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "fx");

            migrationBuilder.CreateTable(
                name: "hedges",
                schema: "fx",
                columns: table => new
                {
                    HedgeId = table.Column<string>(type: "text", nullable: false),
                    HedgeType = table.Column<string>(type: "text", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    QuoteCurrency = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Rate = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    ExpiryDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ClosedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    UnrealizedPnL = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_hedges", x => x.HedgeId);
                });

            migrationBuilder.CreateTable(
                name: "orders",
                schema: "fx",
                columns: table => new
                {
                    OrderId = table.Column<string>(type: "text", nullable: false),
                    OrderType = table.Column<string>(type: "text", nullable: false),
                    BaseCurrency = table.Column<string>(type: "text", nullable: false),
                    QuoteCurrency = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Rate = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    TargetRate = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: true),
                    Status = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExecutedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_orders", x => x.OrderId);
                });

            migrationBuilder.CreateTable(
                name: "quotes",
                schema: "fx",
                columns: table => new
                {
                    QuoteId = table.Column<string>(type: "text", nullable: false),
                    FromCurrency = table.Column<string>(type: "text", nullable: false),
                    ToCurrency = table.Column<string>(type: "text", nullable: false),
                    FromAmount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    ToAmount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Rate = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ValidUntil = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_quotes", x => x.QuoteId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_hedges_Status",
                schema: "fx",
                table: "hedges",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_orders_BaseCurrency",
                schema: "fx",
                table: "orders",
                column: "BaseCurrency");

            migrationBuilder.CreateIndex(
                name: "IX_orders_CreatedAt",
                schema: "fx",
                table: "orders",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_orders_Status",
                schema: "fx",
                table: "orders",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_quotes_ValidUntil",
                schema: "fx",
                table: "quotes",
                column: "ValidUntil");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "hedges",
                schema: "fx");

            migrationBuilder.DropTable(
                name: "orders",
                schema: "fx");

            migrationBuilder.DropTable(
                name: "quotes",
                schema: "fx");
        }
    }
}
