using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.PostgreSql
{
    /// <summary>
    /// AddTreasuryVaultBeneficiaries — the standing allow-list of destination accounts a vault
    /// may pay. This is deliberately separate from treasury_vault_entitlements: that table says
    /// who may draw FROM a vault, this one says who the vault may pay TO. Collapsing them would
    /// mean granting an employee draw rights in order to pay them a salary.
    ///
    /// Created EMPTY. An empty allow-list permits no destination, which is the correct starting
    /// state; entries are added under their own gated runbook from the authoritative beneficiary
    /// source, never inferred from prior transfers.
    /// </summary>
    public partial class AddTreasuryVaultBeneficiaries : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
                CREATE TABLE IF NOT EXISTS ""treasury_vault_beneficiaries"" (
                    ""tenant_id""           text        NOT NULL,
                    ""vault_id""            text        NOT NULL,
                    ""beneficiary_account"" text        NOT NULL,
                    ""currency""            text        NOT NULL,
                    ""beneficiary_name""    text        NOT NULL DEFAULT '',
                    ""purpose""             text        NOT NULL DEFAULT '',
                    ""is_active""           boolean     NOT NULL DEFAULT true,
                    ""approved_by""         text        NOT NULL,
                    ""approved_at_utc""     timestamptz NOT NULL DEFAULT now(),
                    ""expires_at_utc""      timestamptz NULL,
                    ""evidence_ref""        text        NOT NULL DEFAULT '',
                    CONSTRAINT ""PK_treasury_vault_beneficiaries""
                        PRIMARY KEY (""tenant_id"", ""vault_id"", ""beneficiary_account"", ""currency"")
                )");

            migrationBuilder.Sql(@"
                CREATE INDEX IF NOT EXISTS ""IX_treasury_vault_beneficiaries_vault""
                    ON ""treasury_vault_beneficiaries"" (""vault_id"", ""is_active"")");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"DROP INDEX IF EXISTS ""IX_treasury_vault_beneficiaries_vault""");
            migrationBuilder.Sql(@"DROP TABLE IF EXISTS ""treasury_vault_beneficiaries""");
        }
    }
}
