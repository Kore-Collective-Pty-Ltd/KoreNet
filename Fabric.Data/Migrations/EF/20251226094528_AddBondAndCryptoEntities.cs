using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddBondAndCryptoEntities : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "bond_records",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bond_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    bond_type = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    face_value = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    currency = table.Column<string>(type: "character varying(10)", maxLength: 10, nullable: true),
                    beneficiary = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    counterparty = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    guarantor = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    issue_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    maturity_date = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    lloyds_policy_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    lloyds_coverage_amount = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    lloyds_max_value = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    lloyds_claims_contact = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    lloyds_claims_email = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    lloyds_claims_phone = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    binance_trading_symbol = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    binance_trading_pair = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    binance_current_price = table.Column<decimal>(type: "numeric(18,8)", precision: 18, scale: 8, nullable: true),
                    binance_volume_24h = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: true),
                    certificate_hash = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    notarised_by = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_bond_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_balances",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    wallet_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    network = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    total_balance = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    available_balance = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    pending_balance = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    staked_balance = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    usd_value = table.Column<decimal>(type: "numeric(18,2)", precision: 18, scale: 2, nullable: false),
                    last_updated = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_balances", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_deposit_addresses",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    wallet_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    address = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    network = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    memo = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_deposit_addresses", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_exchange_quotes",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    quote_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    from_symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    to_symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    from_amount = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    to_amount = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    exchange_rate = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    fee = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    executed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_exchange_quotes", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_staking_records",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    staking_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    wallet_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    apy = table.Column<decimal>(type: "numeric(10,4)", precision: 10, scale: 4, nullable: false),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    staked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    unlock_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    unstaked_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    rewards_earned = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_staking_records", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_transactions",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    transaction_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    tx_hash = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    wallet_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    transaction_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    amount = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    symbol = table.Column<string>(type: "character varying(20)", maxLength: 20, nullable: true),
                    network = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    from_address = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    to_address = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    fee = table.Column<decimal>(type: "numeric(28,18)", precision: 28, scale: 18, nullable: false),
                    confirmations = table.Column<int>(type: "integer", nullable: false),
                    block_number = table.Column<long>(type: "bigint", nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    confirmed_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_transactions", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "crypto_wallets",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    wallet_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    user_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    wallet_name = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: false),
                    wallet_type = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    chain_id = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: true),
                    address = table.Column<string>(type: "character varying(255)", maxLength: 255, nullable: true),
                    supported_networks = table.Column<string>(type: "text", nullable: true),
                    status = table.Column<string>(type: "character varying(50)", maxLength: 50, nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    vault_id = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    metadata = table.Column<string>(type: "text", nullable: true),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    row_version = table.Column<byte[]>(type: "bytea", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_crypto_wallets", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_beneficiary",
                table: "bond_records",
                column: "beneficiary");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_beneficiary_status",
                table: "bond_records",
                columns: new[] { "beneficiary", "status" });

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_bond_id",
                table: "bond_records",
                column: "bond_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_bond_type",
                table: "bond_records",
                column: "bond_type");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_counterparty",
                table: "bond_records",
                column: "counterparty");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_is_active",
                table: "bond_records",
                column: "is_active");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_maturity_date",
                table: "bond_records",
                column: "maturity_date");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_status",
                table: "bond_records",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_status_is_active",
                table: "bond_records",
                columns: new[] { "status", "is_active" });

            migrationBuilder.CreateIndex(
                name: "IX_bond_records_vault_id",
                table: "bond_records",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_balances_wallet_id_symbol",
                table: "crypto_balances",
                columns: new[] { "wallet_id", "symbol" },
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_crypto_deposit_addresses_address",
                table: "crypto_deposit_addresses",
                column: "address");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_deposit_addresses_wallet_id",
                table: "crypto_deposit_addresses",
                column: "wallet_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_deposit_addresses_wallet_id_network",
                table: "crypto_deposit_addresses",
                columns: new[] { "wallet_id", "network" });

            migrationBuilder.CreateIndex(
                name: "IX_crypto_exchange_quotes_quote_id",
                table: "crypto_exchange_quotes",
                column: "quote_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_crypto_exchange_quotes_status",
                table: "crypto_exchange_quotes",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_staking_records_staking_id",
                table: "crypto_staking_records",
                column: "staking_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_crypto_staking_records_status",
                table: "crypto_staking_records",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_staking_records_wallet_id",
                table: "crypto_staking_records",
                column: "wallet_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_transactions_created_at",
                table: "crypto_transactions",
                column: "created_at");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_transactions_status",
                table: "crypto_transactions",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_transactions_transaction_id",
                table: "crypto_transactions",
                column: "transaction_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_crypto_transactions_tx_hash",
                table: "crypto_transactions",
                column: "tx_hash");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_transactions_wallet_id",
                table: "crypto_transactions",
                column: "wallet_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_wallets_status",
                table: "crypto_wallets",
                column: "status");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_wallets_user_id",
                table: "crypto_wallets",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_wallets_vault_id",
                table: "crypto_wallets",
                column: "vault_id");

            migrationBuilder.CreateIndex(
                name: "IX_crypto_wallets_wallet_id",
                table: "crypto_wallets",
                column: "wallet_id",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "bond_records");

            migrationBuilder.DropTable(
                name: "crypto_balances");

            migrationBuilder.DropTable(
                name: "crypto_deposit_addresses");

            migrationBuilder.DropTable(
                name: "crypto_exchange_quotes");

            migrationBuilder.DropTable(
                name: "crypto_staking_records");

            migrationBuilder.DropTable(
                name: "crypto_transactions");

            migrationBuilder.DropTable(
                name: "crypto_wallets");
        }
    }
}
