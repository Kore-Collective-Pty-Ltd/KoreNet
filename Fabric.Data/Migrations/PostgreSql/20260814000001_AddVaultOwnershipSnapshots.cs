using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// AddVaultOwnershipSnapshots — pre-change snapshot store for
    /// RB-VAULT-OWNERSHIP-BACKFILL-001.
    ///
    /// The backfill rewrites ownership and custody columns on Vaults. Every
    /// mutated row is captured here first, together with a checksum over the
    /// columns the runbook is forbidden to touch. Rollback restores from this
    /// table, so it must exist before the runbook may apply any change.
    /// </summary>
    public partial class AddVaultOwnershipSnapshots : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
                CREATE TABLE IF NOT EXISTS ""VaultOwnershipSnapshots"" (
                    ""Id""                        bigserial PRIMARY KEY,
                    ""RunCorrelationId""          uuid        NOT NULL,
                    ""RunbookId""                 text        NOT NULL,
                    ""VaultId""                   text        NOT NULL,
                    ""CapturedAt""                timestamptz NOT NULL DEFAULT now(),
                    ""PriorOwnerId""              text    NOT NULL DEFAULT '',
                    ""PriorJointOwners""          text[]  NOT NULL DEFAULT '{}',
                    ""PriorCustodian""            text    NOT NULL DEFAULT '',
                    ""PriorSecondaryCustodians""  text[]  NOT NULL DEFAULT '{}',
                    ""PriorOwnershipTier""        integer NOT NULL DEFAULT 0,
                    ""PriorOwnershipEvidenceRef"" text    NOT NULL DEFAULT '',
                    ""PriorAuditTrail""           text,
                    ""PriorLastModified""         timestamptz,
                    ""ImmutableChecksum""         text        NOT NULL,
                    CONSTRAINT ""UQ_VaultOwnershipSnapshots_Run_Vault""
                        UNIQUE (""RunCorrelationId"", ""VaultId"")
                )");

            migrationBuilder.Sql(@"
                CREATE INDEX IF NOT EXISTS ""IX_VaultOwnershipSnapshots_Run""
                    ON ""VaultOwnershipSnapshots"" (""RunCorrelationId"")");
            migrationBuilder.Sql(@"
                CREATE INDEX IF NOT EXISTS ""IX_VaultOwnershipSnapshots_Vault""
                    ON ""VaultOwnershipSnapshots"" (""VaultId"")");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"DROP INDEX IF EXISTS ""IX_VaultOwnershipSnapshots_Vault""");
            migrationBuilder.Sql(@"DROP INDEX IF EXISTS ""IX_VaultOwnershipSnapshots_Run""");
            migrationBuilder.Sql(@"DROP TABLE IF EXISTS ""VaultOwnershipSnapshots""");
        }
    }
}
