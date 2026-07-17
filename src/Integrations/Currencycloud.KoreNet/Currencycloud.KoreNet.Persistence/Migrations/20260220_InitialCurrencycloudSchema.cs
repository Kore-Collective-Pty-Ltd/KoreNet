using Microsoft.EntityFrameworkCore.Migrations;
using System;

namespace Currencycloud.KoreNet.Persistence.Migrations
{
    public partial class InitialCurrencycloudSchema : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "AccountLinks",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    LocalAccountId = table.Column<string>(nullable: false),
                    CurrencycloudAccountId = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_AccountLinks", x => x.Id); });
            migrationBuilder.CreateIndex("IX_AccountLinks_ExternalId", "AccountLinks", "ExternalId", unique: true);

            migrationBuilder.CreateTable(
                name: "Beneficiaries",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    AccountId = table.Column<string>(nullable: false),
                    Name = table.Column<string>(nullable: false),
                    BankCountry = table.Column<string>(nullable: false),
                    Currency = table.Column<string>(nullable: false),
                    Iban = table.Column<string>(nullable: false),
                    Bic = table.Column<string>(nullable: false),
                    AccountNumber = table.Column<string>(nullable: false),
                    RoutingCode = table.Column<string>(nullable: false),
                    Address = table.Column<string>(nullable: false),
                    City = table.Column<string>(nullable: false),
                    State = table.Column<string>(nullable: false),
                    PostalCode = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_Beneficiaries", x => x.Id); });
            migrationBuilder.CreateIndex("IX_Beneficiaries_ExternalId", "Beneficiaries", "ExternalId", unique: true);

            migrationBuilder.CreateTable(
                name: "Payments",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    AccountId = table.Column<string>(nullable: false),
                    BeneficiaryId = table.Column<string>(nullable: false),
                    Amount = table.Column<decimal>(nullable: false),
                    Currency = table.Column<string>(nullable: false),
                    Reference = table.Column<string>(nullable: false),
                    EndToEndId = table.Column<string>(nullable: false),
                    Uetr = table.Column<string>(nullable: false),
                    PurposeCode = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    IdempotencyKey = table.Column<string>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_Payments", x => x.Id); });
            migrationBuilder.CreateIndex("IX_Payments_ExternalId", "Payments", "ExternalId", unique: true);
            migrationBuilder.CreateIndex("IX_Payments_CorrelationId", "Payments", "CorrelationId");
            migrationBuilder.CreateIndex("IX_Payments_Status_CreatedAt", "Payments", new[] { "Status", "CreatedAt" });
            migrationBuilder.CreateIndex("IX_Payments_IdempotencyKey", "Payments", "IdempotencyKey", unique: true);

            migrationBuilder.CreateTable(
                name: "Transactions",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    PaymentId = table.Column<string>(nullable: false),
                    Type = table.Column<string>(nullable: false),
                    Amount = table.Column<decimal>(nullable: false),
                    Currency = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_Transactions", x => x.Id); });
            migrationBuilder.CreateIndex("IX_Transactions_ExternalId", "Transactions", "ExternalId", unique: true);

            migrationBuilder.CreateTable(
                name: "Conversions",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    PaymentId = table.Column<string>(nullable: false),
                    SellAmount = table.Column<decimal>(nullable: false),
                    BuyAmount = table.Column<decimal>(nullable: false),
                    SellCurrency = table.Column<string>(nullable: false),
                    BuyCurrency = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_Conversions", x => x.Id); });
            migrationBuilder.CreateIndex("IX_Conversions_ExternalId", "Conversions", "ExternalId", unique: true);

            migrationBuilder.CreateTable(
                name: "IntegrationOperations",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    OperationType = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_IntegrationOperations", x => x.Id); });
            migrationBuilder.CreateIndex("IX_IntegrationOperations_CorrelationId", "IntegrationOperations", "CorrelationId");

            migrationBuilder.CreateTable(
                name: "WebhookInbox",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    ExternalId = table.Column<Guid>(nullable: false),
                    EventType = table.Column<string>(nullable: false),
                    RawPayload = table.Column<string>(nullable: false),
                    Status = table.Column<string>(nullable: false),
                    ReasonCode = table.Column<string>(nullable: false),
                    CorrelationId = table.Column<string>(nullable: false),
                    TenantId = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    ProcessedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_WebhookInbox", x => x.Id); });
            migrationBuilder.CreateIndex("IX_WebhookInbox_ExternalId", "WebhookInbox", "ExternalId", unique: true);

            migrationBuilder.CreateTable(
                name: "CertificationScorecards",
                columns: table => new
                {
                    Id = table.Column<long>(nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Corridor = table.Column<string>(nullable: false),
                    Score = table.Column<int>(nullable: false),
                    ExecutionEnabled = table.Column<bool>(nullable: false),
                    RawMetaJson = table.Column<string>(nullable: false),
                    CreatedAt = table.Column<DateTime>(nullable: false),
                    UpdatedAt = table.Column<DateTime>(nullable: false)
                },
                constraints: table => { table.PrimaryKey("PK_CertificationScorecards", x => x.Id); });
            migrationBuilder.CreateIndex("IX_CertificationScorecards_Corridor", "CertificationScorecards", "Corridor");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable("AccountLinks");
            migrationBuilder.DropTable("Beneficiaries");
            migrationBuilder.DropTable("Payments");
            migrationBuilder.DropTable("Transactions");
            migrationBuilder.DropTable("Conversions");
            migrationBuilder.DropTable("IntegrationOperations");
            migrationBuilder.DropTable("WebhookInbox");
            migrationBuilder.DropTable("CertificationScorecards");
        }
    }
}
