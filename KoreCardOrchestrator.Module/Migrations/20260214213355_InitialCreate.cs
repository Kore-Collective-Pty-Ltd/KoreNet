using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreCardOrchestrator.Module.Migrations
{
    /// <inheritdoc />
    public partial class InitialCreate : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "cards",
                columns: table => new
                {
                    id = table.Column<string>(type: "text", nullable: false),
                    user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    masked_pan = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    card_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    issued_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    daily_limit = table.Column<decimal>(type: "numeric", nullable: false),
                    monthly_limit = table.Column<decimal>(type: "numeric", nullable: false),
                    transaction_limit = table.Column<decimal>(type: "numeric", nullable: false),
                    max_transactions_per_day = table.Column<int>(type: "integer", nullable: false),
                    online_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    international_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    contactless_enabled = table.Column<bool>(type: "boolean", nullable: false),
                    metadata = table.Column<string>(type: "jsonb", nullable: false, defaultValue: "{}"),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_cards", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "card_transactions",
                columns: table => new
                {
                    id = table.Column<string>(type: "text", nullable: false),
                    card_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    transaction_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric", nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: false),
                    merchant_name = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    auth_code = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    decline_reason = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_transactions", x => x.id);
                    table.ForeignKey(
                        name: "FK_card_transactions_cards_card_id",
                        column: x => x.card_id,
                        principalTable: "cards",
                        principalColumn: "id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "ix_card_transactions_card_id",
                table: "card_transactions",
                column: "card_id");

            migrationBuilder.CreateIndex(
                name: "ix_card_transactions_card_timestamp",
                table: "card_transactions",
                columns: new[] { "card_id", "timestamp" });

            migrationBuilder.CreateIndex(
                name: "ix_card_transactions_status",
                table: "card_transactions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_card_transactions_timestamp",
                table: "card_transactions",
                column: "timestamp");

            migrationBuilder.CreateIndex(
                name: "ix_cards_card_type",
                table: "cards",
                column: "card_type");

            migrationBuilder.CreateIndex(
                name: "ix_cards_status",
                table: "cards",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "ix_cards_user_id",
                table: "cards",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "ix_cards_user_status",
                table: "cards",
                columns: new[] { "user_id", "status" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "card_transactions");

            migrationBuilder.DropTable(
                name: "cards");
        }
    }
}
