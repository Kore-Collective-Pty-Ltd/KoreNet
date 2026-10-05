using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// AddTreasuryVaultEntitlements — the authoritative record of which principal, in which
    /// tenant, may draw on which treasury vault, up to what amount, in what currency.
    ///
    /// Before this table there was no such record: any authenticated caller could queue a bank
    /// transfer from any known vault. The table is created EMPTY on purpose. An empty table
    /// denies everything, which is the correct starting state; grants are inserted deliberately
    /// under their own gated runbook, never by this migration and never inferred from existing
    /// vault rows.
    /// </summary>
    public partial class AddTreasuryVaultEntitlements : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
                CREATE TABLE IF NOT EXISTS ""treasury_vault_entitlements"" (
                    ""tenant_id""      text           NOT NULL,
                    ""principal_id""   text           NOT NULL,
                    ""vault_id""       text           NOT NULL,
                    ""currency""       text           NOT NULL,
                    ""max_amount""     numeric(18,2)  NOT NULL,
                    ""is_active""      boolean        NOT NULL DEFAULT true,
                    ""granted_by""     text           NOT NULL,
                    ""granted_at_utc"" timestamptz    NOT NULL DEFAULT now(),
                    ""expires_at_utc"" timestamptz    NULL,
                    ""evidence_ref""   text           NOT NULL DEFAULT '',
                    CONSTRAINT ""PK_treasury_vault_entitlements""
                        PRIMARY KEY (""tenant_id"", ""principal_id"", ""vault_id"", ""currency""),
                    CONSTRAINT ""CK_treasury_vault_entitlements_max_amount""
                        CHECK (""max_amount"" > 0)
                )");

            migrationBuilder.Sql(@"
                CREATE INDEX IF NOT EXISTS ""IX_treasury_vault_entitlements_vault""
                    ON ""treasury_vault_entitlements"" (""vault_id"", ""is_active"")");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"DROP INDEX IF EXISTS ""IX_treasury_vault_entitlements_vault""");
            migrationBuilder.Sql(@"DROP TABLE IF EXISTS ""treasury_vault_entitlements""");
        }
    }
}
