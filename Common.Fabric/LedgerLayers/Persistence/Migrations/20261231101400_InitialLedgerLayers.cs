using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Common.Fabric.LedgerLayers.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class InitialLedgerLayers : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "ledger_layers");

            migrationBuilder.CreateTable(
                name: "ledger_layer_anchors",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    DataHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AnchorHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ChainId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    Confirmations = table.Column<int>(type: "int", nullable: false),
                    AnchoredAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    CrossChainJson = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_anchors", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_layer_balances",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    AccountId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Balance = table.Column<decimal>(type: "decimal(38,8)", precision: 38, scale: 8, nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_balances", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_layer_blocks",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    BlockKey = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    BlockNumber = table.Column<long>(type: "bigint", nullable: false),
                    PreviousHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    BlockHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MerkleRoot = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EntriesJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ConsensusState = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Timestamp = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_blocks", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_layer_contracts",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ContractAddress = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    ContractId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ContractType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ParametersJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    ChainId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    DeployedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    Status = table.Column<string>(type: "nvarchar(max)", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_contracts", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_layer_entries",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    EntryId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    TransactionId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    KoreId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    AccountId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    VaultId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    EntryType = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Amount = table.Column<decimal>(type: "decimal(38,8)", precision: 38, scale: 8, nullable: false),
                    Currency = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    State = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    Description = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CounterpartyAccountId = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    SourceLayer = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LickSignature = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    LickVariant = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    MetadataJson = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "datetime2", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_entries", x => x.Id);
                });

            migrationBuilder.CreateTable(
                name: "ledger_layer_heads",
                schema: "ledger_layers",
                columns: table => new
                {
                    Id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("SqlServer:Identity", "1, 1"),
                    Layer = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    HeadNumber = table.Column<long>(type: "bigint", nullable: false),
                    HeadHash = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    UpdatedAt = table.Column<DateTime>(type: "datetime2", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ledger_layer_heads", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_anchors_Layer_TransactionId",
                schema: "ledger_layers",
                table: "ledger_layer_anchors",
                columns: new[] { "Layer", "TransactionId" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_balances_Layer_AccountId_Currency",
                schema: "ledger_layers",
                table: "ledger_layer_balances",
                columns: new[] { "Layer", "AccountId", "Currency" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_blocks_BlockKey",
                schema: "ledger_layers",
                table: "ledger_layer_blocks",
                column: "BlockKey",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_blocks_Layer_BlockNumber",
                schema: "ledger_layers",
                table: "ledger_layer_blocks",
                columns: new[] { "Layer", "BlockNumber" });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_contracts_Layer_ContractAddress",
                schema: "ledger_layers",
                table: "ledger_layer_contracts",
                columns: new[] { "Layer", "ContractAddress" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_entries_EntryId",
                schema: "ledger_layers",
                table: "ledger_layer_entries",
                column: "EntryId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_entries_Layer_AccountId",
                schema: "ledger_layers",
                table: "ledger_layer_entries",
                columns: new[] { "Layer", "AccountId" });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_entries_Layer_TransactionId",
                schema: "ledger_layers",
                table: "ledger_layer_entries",
                columns: new[] { "Layer", "TransactionId" });

            migrationBuilder.CreateIndex(
                name: "IX_ledger_layer_heads_Layer",
                schema: "ledger_layers",
                table: "ledger_layer_heads",
                column: "Layer",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "ledger_layer_anchors",
                schema: "ledger_layers");

            migrationBuilder.DropTable(
                name: "ledger_layer_balances",
                schema: "ledger_layers");

            migrationBuilder.DropTable(
                name: "ledger_layer_blocks",
                schema: "ledger_layers");

            migrationBuilder.DropTable(
                name: "ledger_layer_contracts",
                schema: "ledger_layers");

            migrationBuilder.DropTable(
                name: "ledger_layer_entries",
                schema: "ledger_layers");

            migrationBuilder.DropTable(
                name: "ledger_layer_heads",
                schema: "ledger_layers");
        }
    }
}
