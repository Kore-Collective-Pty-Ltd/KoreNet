using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <summary>
    /// VaultArrayColumnsDefaultEmptySet — the four text[] columns on "Vaults" map to
    /// non-nullable string[] properties, so a single NULL fails materialisation and
    /// returns 500 for the ENTIRE vault list, not just the offending row.
    ///
    /// Observed 2026-09-21: 1 NULL row out of 822 made GET /api/v1/vaults unavailable
    /// with "Column 'IssuedCards' is null."
    ///
    /// Backfills NULL to the empty set and defaults the columns so the state cannot
    /// recur. Touches no balance, owner or entitlement.
    /// </summary>
    public partial class VaultArrayColumnsDefaultEmptySet : Migration
    {
        private static readonly string[] ArrayColumns =
        {
            "IssuedCards",
            "PairedWallets",
            "AuthorizedSigners",
            "IntegrationTags"
        };

        protected override void Up(MigrationBuilder migrationBuilder)
        {
            foreach (var column in ArrayColumns)
            {
                migrationBuilder.Sql($@"
                    UPDATE ""Vaults"" SET ""{column}"" = '{{}}'::text[]
                    WHERE ""{column}"" IS NULL;");

                migrationBuilder.Sql($@"
                    ALTER TABLE ""Vaults""
                    ALTER COLUMN ""{column}"" SET DEFAULT '{{}}'::text[];");
            }
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // The backfill is not reversed: restoring NULL would reinstate the outage.
            foreach (var column in ArrayColumns)
            {
                migrationBuilder.Sql($@"
                    ALTER TABLE ""Vaults""
                    ALTER COLUMN ""{column}"" DROP DEFAULT;");
            }
        }
    }
}
