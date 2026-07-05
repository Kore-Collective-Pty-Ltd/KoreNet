using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class FixVaultArrayColumnTypes : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Fix AuthorizedSigners column from text to text[]
            // Convert existing data: empty/null -> empty array, comma-separated -> array
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" TYPE text[]
                USING CASE
                    WHEN ""AuthorizedSigners"" IS NULL OR ""AuthorizedSigners"" = '' THEN ARRAY[]::text[]
                    ELSE string_to_array(""AuthorizedSigners"", ',')
                END;
            ");

            // Fix PairedWallets column from text to text[]
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" TYPE text[]
                USING CASE
                    WHEN ""PairedWallets"" IS NULL OR ""PairedWallets"" = '' THEN ARRAY[]::text[]
                    ELSE string_to_array(""PairedWallets"", ',')
                END;
            ");

            // Fix IssuedCards column from text to text[]
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" TYPE text[]
                USING CASE
                    WHEN ""IssuedCards"" IS NULL OR ""IssuedCards"" = '' THEN ARRAY[]::text[]
                    ELSE string_to_array(""IssuedCards"", ',')
                END;
            ");

            // Set NOT NULL constraint with default empty array
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" SET DEFAULT ARRAY[]::text[];
                
                UPDATE ""Vaults"" SET ""AuthorizedSigners"" = ARRAY[]::text[] WHERE ""AuthorizedSigners"" IS NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" SET NOT NULL;
            ");

            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" SET DEFAULT ARRAY[]::text[];
                
                UPDATE ""Vaults"" SET ""PairedWallets"" = ARRAY[]::text[] WHERE ""PairedWallets"" IS NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" SET NOT NULL;
            ");

            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" SET DEFAULT ARRAY[]::text[];
                
                UPDATE ""Vaults"" SET ""IssuedCards"" = ARRAY[]::text[] WHERE ""IssuedCards"" IS NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" SET NOT NULL;
            ");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Revert AuthorizedSigners back to text
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" DROP NOT NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" DROP DEFAULT;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""AuthorizedSigners"" TYPE text
                USING array_to_string(""AuthorizedSigners"", ',');
            ");

            // Revert PairedWallets back to text
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" DROP NOT NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" DROP DEFAULT;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""PairedWallets"" TYPE text
                USING array_to_string(""PairedWallets"", ',');
            ");

            // Revert IssuedCards back to text
            migrationBuilder.Sql(@"
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" DROP NOT NULL;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" DROP DEFAULT;
                
                ALTER TABLE ""Vaults""
                ALTER COLUMN ""IssuedCards"" TYPE text
                USING array_to_string(""IssuedCards"", ',');
            ");
        }
    }
}
