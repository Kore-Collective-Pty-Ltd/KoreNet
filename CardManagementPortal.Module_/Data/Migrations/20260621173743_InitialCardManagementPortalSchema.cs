using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace CardManagementPortal.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialCardManagementPortalSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "cardmgmt");

            migrationBuilder.CreateTable(
                name: "card_settings",
                schema: "cardmgmt",
                columns: table => new
                {
                    CardId = table.Column<string>(type: "text", nullable: false),
                    DailySpendLimit = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    DailyAtmLimit = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    SingleTransactionLimit = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    OnlineTransactionLimit = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    ContactlessEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    OnlineTransactionsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    InternationalEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    AtmWithdrawalsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    RecurringPaymentsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    PreferredCurrency = table.Column<string>(type: "text", nullable: false),
                    AutoPayEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    AutoPayAmount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: true),
                    StatementDelivery = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_settings", x => x.CardId);
                });

            migrationBuilder.CreateTable(
                name: "disputes",
                schema: "cardmgmt",
                columns: table => new
                {
                    DisputeId = table.Column<string>(type: "text", nullable: false),
                    CardId = table.Column<string>(type: "text", nullable: false),
                    TransactionId = table.Column<string>(type: "text", nullable: false),
                    Reason = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Resolution = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_disputes", x => x.DisputeId);
                });

            migrationBuilder.CreateTable(
                name: "notification_preferences",
                schema: "cardmgmt",
                columns: table => new
                {
                    UserId = table.Column<string>(type: "text", nullable: false),
                    EmailEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    SmsEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    PushEnabled = table.Column<bool>(type: "boolean", nullable: false),
                    TransactionAlerts = table.Column<bool>(type: "boolean", nullable: false),
                    FraudAlerts = table.Column<bool>(type: "boolean", nullable: false),
                    StatementReady = table.Column<bool>(type: "boolean", nullable: false),
                    PaymentReminders = table.Column<bool>(type: "boolean", nullable: false),
                    PromotionalOffers = table.Column<bool>(type: "boolean", nullable: false),
                    TransactionAlertThreshold = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_notification_preferences", x => x.UserId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_disputes_CardId",
                schema: "cardmgmt",
                table: "disputes",
                column: "CardId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_CreatedAt",
                schema: "cardmgmt",
                table: "disputes",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_Status",
                schema: "cardmgmt",
                table: "disputes",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_TransactionId",
                schema: "cardmgmt",
                table: "disputes",
                column: "TransactionId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "card_settings",
                schema: "cardmgmt");

            migrationBuilder.DropTable(
                name: "disputes",
                schema: "cardmgmt");

            migrationBuilder.DropTable(
                name: "notification_preferences",
                schema: "cardmgmt");
        }
    }
}
