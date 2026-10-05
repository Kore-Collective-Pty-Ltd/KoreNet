using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// SeedVzUsdVault — ensures VZ-USD-VAULT exists in both Vaults and VaultBalances.
    ///
    /// Root cause: the VaultReservationV2 migration seeded VaultBalances from the Vaults
    /// table at migration time, but VZ-USD-VAULT was not yet registered in Vaults, so it
    /// received no VaultBalances row.  PrepareReservationAsync then threw VAULT_NOT_FOUND
    /// which the controller surfaced as INTERNAL_ERROR.
    ///
    /// This migration:
    ///   1. Upserts VZ-USD-VAULT into the Vaults table (no-op if already present).
    ///   2. Upserts its VaultBalances row (no-op if already present).
    ///
    /// Both statements use ON CONFLICT DO NOTHING so they are safe to re-run on any
    /// environment where the row already exists.
    /// </summary>
    public partial class SeedVzUsdVault : Migration
    {
        private const string VaultId  = "VZ-USD-VAULT";
        private const string Currency = "USD";
        private const double Balance  = 50_000_000_000.0;  // 50 B USD — matches seed_all_vaults.py

        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // 1. Insert VZ-USD-VAULT into Vaults if it is not already there.
            //    All non-nullable columns in VaultRecord are given sensible defaults.
            migrationBuilder.Sql($@"
                INSERT INTO ""Vaults"" (
                    ""Id"", ""OwnerId"", ""Balance"", ""EncryptedOwnerId"",
                    ""VaultType"", ""OrganizationType"", ""IsPayLockXVault"",
                    ""MultiSigThreshold"", ""AuthorizedSigners"",
                    ""WeeklyLimit"", ""DailyLimit"", ""PerTxLimit"",
                    ""CallableInsuranceBondId"", ""RegulatoryComplianceLevel"",
                    ""EnableInfinityFeatures"", ""EnableDrawdownManagement"",
                    ""EnableImmediateSettlement"", ""Custodian"",
                    ""IntegrationTags"", ""CreatedAt"", ""LastModified"",
                    ""IsLocked"", ""Currency"", ""VaultName"",
                    ""PairedWallets"", ""IssuedCards""
                )
                VALUES (
                    '{VaultId}', 'vector-zulu', {Balance}, '',
                    1, 0, FALSE,
                    1, '{{}}',
                    1000000, 200000, 100000,
                    '', '',
                    FALSE, FALSE,
                    FALSE, '',
                    '{{}}', NOW(), NOW(),
                    FALSE, '{Currency}', 'Vector Zulu USD Vault',
                    '{{}}', '{{}}'
                )
                ON CONFLICT (""Id"") DO NOTHING");

            // 2. Seed VaultBalances row — derives available balance directly from the
            //    Vaults row we just upserted, so the two are always in sync.
            migrationBuilder.Sql($@"
                INSERT INTO ""VaultBalances"" (""VaultId"", ""Currency"", ""AvailableBalance"", ""ReservedBalance"", ""UpdatedAt"")
                SELECT ""Id"",
                       ""Currency"",
                       GREATEST(CAST(""Balance"" AS numeric(18,2)), 0),
                       0,
                       NOW()
                FROM ""Vaults""
                WHERE ""Id"" = '{VaultId}'
                ON CONFLICT (""VaultId"") DO NOTHING");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Remove the seeded rows — only safe to do in non-production environments
            // where no reservations against this vault yet exist.
            migrationBuilder.Sql($@"DELETE FROM ""VaultBalances"" WHERE ""VaultId"" = '{VaultId}'");
            migrationBuilder.Sql($@"DELETE FROM ""Vaults"" WHERE ""Id"" = '{VaultId}'");
        }
    }
}
