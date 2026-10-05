using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// AddVaultOwnershipStructure — separates ownership from custody on VaultRecord.
    ///
    /// VaultRecord carried a single OwnerId and a single Custodian. Governing
    /// instruments (e.g. Investec certificate 103.357.777) record an entity owner,
    /// a joint natural-person owner, and two named custodians. Unable to express
    /// that, seed and generator code wrote the operating tenant into OwnerId and
    /// left Custodian empty — so vault records assert ownership that contradicts
    /// the instruments they are meant to reflect.
    ///
    /// Additive only. No ownership value is written here; backfill runs under a
    /// separate gated runbook once the governing instrument per vault is identified.
    /// </summary>
    public partial class AddVaultOwnershipStructure : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                    ADD COLUMN IF NOT EXISTS ""SecondaryCustodians""  text[]  NOT NULL DEFAULT '{}',
                    ADD COLUMN IF NOT EXISTS ""JointOwners""          text[]  NOT NULL DEFAULT '{}',
                    ADD COLUMN IF NOT EXISTS ""OwnershipTier""        integer NOT NULL DEFAULT 0,
                    ADD COLUMN IF NOT EXISTS ""OwnershipEvidenceRef"" text    NOT NULL DEFAULT ''");

            migrationBuilder.Sql(@"
                CREATE INDEX IF NOT EXISTS ""IX_Vaults_OwnershipTier""
                    ON ""Vaults"" (""OwnershipTier"")");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"DROP INDEX IF EXISTS ""IX_Vaults_OwnershipTier""");
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                    DROP COLUMN IF EXISTS ""OwnershipEvidenceRef"",
                    DROP COLUMN IF EXISTS ""OwnershipTier"",
                    DROP COLUMN IF EXISTS ""JointOwners"",
                    DROP COLUMN IF EXISTS ""SecondaryCustodians""");
        }
    }
}
