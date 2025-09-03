using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Data.Migrations
{
    /// <inheritdoc />
    public partial class AddULLSnapshots : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "Identities",
                columns: table => new
                {
                    Id = table.Column<string>(type: "nvarchar(34)", maxLength: 34, nullable: false),
                    Username = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Email = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PasswordHash = table.Column<byte[]>(type: "varbinary(max)", nullable: true),
                    PasswordSalt = table.Column<byte[]>(type: "varbinary(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    DisplayNumber = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Identities", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "KoreCurrencies",
                columns: table => new
                {
                    Code = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false),
                    Hex = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreCurrencies", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreGuidRegistry",
                columns: table => new
                {
                    DisplayId = table.Column<string>(type: "nvarchar(34)", maxLength: 34, nullable: false),
                    FullGuid = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Metadata = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreGuidRegistry", x => x.DisplayId);
                });

            migrationBuilder.CreateTable(
                name: "KoreIdTypes",
                columns: table => new
                {
                    Code = table.Column<string>(type: "nvarchar(2)", maxLength: 2, nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreIdTypes", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreNetworkCurrents",
                columns: table => new
                {
                    Code = table.Column<string>(type: "nvarchar(8)", maxLength: 8, nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetworkCurrents", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreNetworks",
                columns: table => new
                {
                    Code = table.Column<string>(type: "nvarchar(5)", maxLength: 5, nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreNetworks", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "KoreSequences",
                columns: table => new
                {
                    MonthYear = table.Column<string>(type: "nvarchar(4)", maxLength: 4, nullable: false),
                    CurrentType = table.Column<string>(type: "nvarchar(2)", maxLength: 2, nullable: false),
                    Treasury = table.Column<string>(type: "nvarchar(1)", maxLength: 1, nullable: false),
                    Network = table.Column<string>(type: "nvarchar(5)", maxLength: 5, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(3)", maxLength: 3, nullable: false),
                    ParentSequence = table.Column<int>(type: "int", nullable: false),
                    CurrentSequence = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreSequences", x => new { x.MonthYear, x.CurrentType, x.Treasury, x.Network, x.Currency });
                });

            migrationBuilder.CreateTable(
                name: "KoreTreasuries",
                columns: table => new
                {
                    Code = table.Column<string>(type: "nvarchar(1)", maxLength: 1, nullable: false),
                    Name = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_KoreTreasuries", x => x.Code);
                });

            migrationBuilder.CreateTable(
                name: "Sequences",
                columns: table => new
                {
                    Type = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    MonthYear = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    CurrentId = table.Column<int>(type: "int", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Sequences", x => new { x.Type, x.MonthYear });
                });

            migrationBuilder.CreateTable(
                name: "StagedTransactions",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    Type = table.Column<string>(type: "nvarchar(32)", maxLength: 32, nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(38,18)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    State = table.Column<int>(type: "int", nullable: false),
                    PreparedAt = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    ExpiresAt = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    PreparedBy = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    ApprovalsJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    MetadataJson = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RowVersion = table.Column<byte[]>(type: "rowversion", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_StagedTransactions", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ULLSnapshots",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    Timestamp = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    UllValue = table.Column<decimal>(type: "decimal(18,2)", nullable: false),
                    Aggregated = table.Column<decimal>(type: "decimal(18,2)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ULLSnapshots", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Values",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Key = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Value = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Owner = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Updated = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Values", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "Vaults",
                columns: table => new
                {
                    Id = table.Column<string>(type: "nvarchar(34)", maxLength: 34, nullable: false),
                    Balance = table.Column<double>(type: "float", nullable: false),
                    EncryptedOwnerId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    VaultType = table.Column<int>(type: "int", nullable: false),
                    IsPayLockXVault = table.Column<bool>(type: "bit", nullable: false),
                    MultiSigThreshold = table.Column<int>(type: "int", nullable: false),
                    AuthorizedSigners = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    WeeklyLimit = table.Column<double>(type: "float", nullable: false),
                    CallableInsuranceBondId = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Jurisdiction = table.Column<int>(type: "int", nullable: true),
                    RegulatoryComplianceLevel = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastModified = table.Column<DateTime>(type: "datetime2", nullable: false),
                    AuditTrail = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IsLocked = table.Column<bool>(type: "bit", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    VaultName = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    PairedWallets = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IssuedCards = table.Column<string>(type: "nvarchar(max)", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Vaults", x => x.Id);
                    table.CheckConstraint("CK_Vault_Amount_Ceiling", "WeeklyLimit <= 10000000 AND DailyLimit <= 2000000");
                    table.CheckConstraint("CK_Vault_Limits_Positive", "WeeklyLimit > 0 AND DailyLimit > 0 AND PerTxLimit > 0");
                });

            migrationBuilder.CreateTable(
                name: "BankAccountPairings",
                columns: table => new
                {
                    Id = table.Column<string>(type: "nvarchar(34)", maxLength: 34, nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(34)", maxLength: 34, nullable: true),
                    BankName = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    SwiftCode = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    RoutingNumber = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    IBAN = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AccountNumber = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    AuthorizedSigners = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    Jurisdiction = table.Column<int>(type: "int", nullable: false),
                    IsActive = table.Column<bool>(type: "bit", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    LastModified = table.Column<DateTime>(type: "datetime2", nullable: false),
                    IsGlobalCollateralAccount = table.Column<bool>(type: "bit", nullable: false),
                    IsNostroAccount = table.Column<bool>(type: "bit", nullable: false),
                    IsInfinityAccount = table.Column<bool>(type: "bit", nullable: false),
                    CollateralAccountType = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    NostroAccountReference = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    EscrowEnabled = table.Column<bool>(type: "bit", nullable: false),
                    LedgerSyncEnabled = table.Column<bool>(type: "bit", nullable: false),
                    STPEnabled = table.Column<bool>(type: "bit", nullable: false),
                    MoneyCreationEnabled = table.Column<bool>(type: "bit", nullable: false),
                    GoldCertificatesEnabled = table.Column<bool>(type: "bit", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BankAccountPairings", x => x.Id);
                    table.CheckConstraint("CK_Banking_Features_Valid", "EscrowEnabled IN (0,1) AND LedgerSyncEnabled IN (0,1) AND STPEnabled IN (0,1)");
                    table.ForeignKey(
                        name: "FK_BankAccountPairings_Vaults_VaultId",
                        column: x => x.VaultId,
                        principalTable: "Vaults",
                        principalColumn: "Id");
                });

            migrationBuilder.CreateIndex(
                name: "IX_BankAccountPairings_VaultId",
                table: "BankAccountPairings",
                column: "VaultId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "BankAccountPairings");

            migrationBuilder.DropTable(
                name: "Identities");

            migrationBuilder.DropTable(
                name: "KoreCurrencies");

            migrationBuilder.DropTable(
                name: "KoreGuidRegistry");

            migrationBuilder.DropTable(
                name: "KoreIdTypes");

            migrationBuilder.DropTable(
                name: "KoreNetworkCurrents");

            migrationBuilder.DropTable(
                name: "KoreNetworks");

            migrationBuilder.DropTable(
                name: "KoreSequences");

            migrationBuilder.DropTable(
                name: "KoreTreasuries");

            migrationBuilder.DropTable(
                name: "Sequences");

            migrationBuilder.DropTable(
                name: "StagedTransactions");

            migrationBuilder.DropTable(
                name: "ULLSnapshots");

            migrationBuilder.DropTable(
                name: "Values");

            migrationBuilder.DropTable(
                name: "Vaults");
        }
    }
}
