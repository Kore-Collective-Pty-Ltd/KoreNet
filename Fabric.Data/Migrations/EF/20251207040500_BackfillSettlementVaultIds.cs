using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    /// <summary>
    /// Data migration to backfill vault_id on settlement_transactions.
    /// This links existing settlement transactions to their corresponding vaults
    /// based on the customer_id field matching the vault Id.
    /// 
    /// PRODUCTION NOTE: This migration was applied manually to production on 2025-12-07 04:04:29 UTC.
    /// This migration file exists for:
    /// 1. Auditability - documenting the data fix in version control
    /// 2. Environment consistency - ensuring other environments receive the same fix
    /// 3. Migration history - tracking all database changes through EF migrations
    /// </summary>
    public partial class BackfillSettlementVaultIds : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Backfill vault_id from customer_id where customer_id matches a vault Id
            // This is idempotent - running it multiple times has no effect after the first run
            // because the WHERE clause filters for vault_id IS NULL
            migrationBuilder.Sql(@"
                UPDATE settlement_transactions 
                SET 
                    vault_id = customer_id,
                    reconciled_at = NOW()
                WHERE vault_id IS NULL 
                  AND customer_id IS NOT NULL
                  AND customer_id IN (SELECT ""Id"" FROM ""Vaults"");
            ");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Reverse the backfill by clearing vault_id and reconciled_at
            // Only affects rows where vault_id matches customer_id (i.e., rows we backfilled)
            migrationBuilder.Sql(@"
                UPDATE settlement_transactions 
                SET 
                    vault_id = NULL,
                    reconciled_at = NULL
                WHERE vault_id = customer_id
                  AND vault_id IS NOT NULL;
            ");
        }
    }
}
