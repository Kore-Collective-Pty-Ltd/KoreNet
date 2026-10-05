using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class RestoreVaultArrayNotNull : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // VaultRecord maps AuthorizedSigners/PairedWallets/IssuedCards as non-nullable
            // string[]. Migration 20251205041500_FixVaultArrayColumnTypes set DEFAULT + NOT NULL
            // to match, but 20251206220352_AddAuditVisibilityRepairs recreated the table with
            // nullable: true and dropped both. A single NULL row therefore fails EF
            // materialisation with "Column 'IssuedCards' is null." and takes down the whole
            // GET /api/v1/vaults listing, not just the offending row.
            migrationBuilder.Sql(@"
                UPDATE ""Vaults"" SET ""AuthorizedSigners"" = ARRAY[]::text[] WHERE ""AuthorizedSigners"" IS NULL;
                UPDATE ""Vaults"" SET ""PairedWallets""     = ARRAY[]::text[] WHERE ""PairedWallets""     IS NULL;
                UPDATE ""Vaults"" SET ""IssuedCards""       = ARRAY[]::text[] WHERE ""IssuedCards""       IS NULL;
                UPDATE ""Vaults"" SET ""IntegrationTags""   = ARRAY[]::text[] WHERE ""IntegrationTags""   IS NULL;
            ");

            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults"" ALTER COLUMN ""AuthorizedSigners"" SET DEFAULT ARRAY[]::text[];
                ALTER TABLE ""Vaults"" ALTER COLUMN ""PairedWallets""     SET DEFAULT ARRAY[]::text[];
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IssuedCards""       SET DEFAULT ARRAY[]::text[];
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IntegrationTags""   SET DEFAULT ARRAY[]::text[];
            ");

            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults"" ALTER COLUMN ""AuthorizedSigners"" SET NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""PairedWallets""     SET NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IssuedCards""       SET NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IntegrationTags""   SET NOT NULL;
            ");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults"" ALTER COLUMN ""AuthorizedSigners"" DROP NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""PairedWallets""     DROP NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IssuedCards""       DROP NOT NULL;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IntegrationTags""   DROP NOT NULL;
            ");

            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults"" ALTER COLUMN ""AuthorizedSigners"" DROP DEFAULT;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""PairedWallets""     DROP DEFAULT;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IssuedCards""       DROP DEFAULT;
                ALTER TABLE ""Vaults"" ALTER COLUMN ""IntegrationTags""   DROP DEFAULT;
            ");
        }
    }
}
