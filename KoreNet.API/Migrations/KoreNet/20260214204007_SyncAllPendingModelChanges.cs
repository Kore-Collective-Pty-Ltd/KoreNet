using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace KoreNet.API.Migrations.KoreNet
{
    /// <inheritdoc />
    public partial class SyncAllPendingModelChanges : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "BankConsents",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    UserId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ConsentId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Provider = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    BankName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    Scope = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: true),
                    Status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    AuthorizationUrl = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    RedirectState = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    RedirectNonce = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    AccessToken = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    RefreshToken = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    TokenExpiry = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    ExpiresAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    AdditionalData = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BankConsents", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "TransactionErrorLogs",
                columns: table => new
                {
                    Id = table.Column<int>(type: "integer", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    Context = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    EntityId = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Operation = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    StatusCode = table.Column<int>(type: "integer", nullable: true),
                    ErrorCode = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    ErrorMessage = table.Column<string>(type: "character varying(2000)", maxLength: 2000, nullable: true),
                    PayloadHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    CorrelationId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UserEmail = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: true),
                    Timestamp = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    AdditionalData = table.Column<string>(type: "character varying(500)", maxLength: 500, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TransactionErrorLogs", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "LinkedBankAccounts",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    ConsentId = table.Column<Guid>(type: "uuid", nullable: false),
                    ProviderAccountId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Provider = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    Name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    AccountNumber = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    SortCode = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Iban = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    Currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    AccountType = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    AvailableBalance = table.Column<decimal>(type: "numeric", nullable: true),
                    BookedBalance = table.Column<decimal>(type: "numeric", nullable: true),
                    LastRefreshedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    SnapshotData = table.Column<string>(type: "jsonb", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_LinkedBankAccounts", x => x.Id);
                    table.ForeignKey(
                        name: "FK_LinkedBankAccounts_BankConsents_ConsentId",
                        column: x => x.ConsentId,
                        principalTable: "BankConsents",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_ConsentId",
                table: "BankConsents",
                column: "ConsentId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_Provider_Status",
                table: "BankConsents",
                columns: new[] { "Provider", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_RedirectState",
                table: "BankConsents",
                column: "RedirectState");

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_Status",
                table: "BankConsents",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_BankConsents_UserId",
                table: "BankConsents",
                column: "UserId");

            migrationBuilder.CreateIndex(
                name: "IX_LinkedBankAccounts_ConsentId",
                table: "LinkedBankAccounts",
                column: "ConsentId");

            migrationBuilder.CreateIndex(
                name: "IX_LinkedBankAccounts_ProviderAccountId_Provider",
                table: "LinkedBankAccounts",
                columns: new[] { "ProviderAccountId", "Provider" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_Context_EntityId",
                table: "TransactionErrorLogs",
                columns: new[] { "Context", "EntityId" });

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_CorrelationId",
                table: "TransactionErrorLogs",
                column: "CorrelationId");

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_Timestamp",
                table: "TransactionErrorLogs",
                column: "Timestamp");

            migrationBuilder.CreateIndex(
                name: "IX_TransactionErrorLogs_UserEmail",
                table: "TransactionErrorLogs",
                column: "UserEmail");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "LinkedBankAccounts");

            migrationBuilder.DropTable(
                name: "TransactionErrorLogs");

            migrationBuilder.DropTable(
                name: "BankConsents");
        }
    }
}
