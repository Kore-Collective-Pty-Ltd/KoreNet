using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    public partial class ClearAllListedEntityAndAfricanRestrictions : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            var now = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ");

            var entityIds = new[]
            {
                "BWM-001", "KC-001", "KORENET-001", "KORECHAIN-001",
                "AM-001", "4ONE7-001", "BFJ-001", "PM-001",
                "CR-001", "EN-001", "LK-001", "EDG-001",
                "DT-001", "MP-001", "PS-001", "JL-001",
                "FVH-001", "TMM-001",
                "MB-001", "LD-001", "NB-001", "JG-001",
                "KS-001", "MTH-001", "DF-001", "RL-001",
                "JB-001", "AD-001", "AK-001"
            };

            foreach (var entityId in entityIds)
            {
                migrationBuilder.Sql(
                    $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_GLOBAL_REMOVAL_OP' WHERE entity_id = '{entityId}' AND is_active = true");
            }

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source = 'SARB' AND is_active = true");

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source = 'SARB_DATASTORE' AND is_active = true");

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source = 'FIC_SANCTIONS' AND is_active = true");

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source LIKE '%_ZA_%' AND is_active = true");

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source IN ('CBK_DATASTORE', 'CBN_DATASTORE', 'BOG_DATASTORE', 'CBE_DATASTORE', 'BAM_DATASTORE', 'BA_DATASTORE', 'BCT_DATASTORE', 'CBL_DATASTORE', 'BOU_DATASTORE', 'BOT_TZ_DATASTORE', 'BOR_DATASTORE', 'NBE_DATASTORE', 'BRB_DATASTORE', 'BOZ_DATASTORE', 'RBZ_DATASTORE', 'RBM_DATASTORE', 'BOM_MZ_DATASTORE', 'BOB_BW_DATASTORE', 'BON_DATASTORE', 'CBS_SZ_DATASTORE', 'CBL_LS_DATASTORE', 'BCEAO_DATASTORE', 'BEAC_DATASTORE', 'BCC_DATASTORE', 'BNA_DATASTORE', 'AfDB_DATASTORE') AND is_active = true");

            migrationBuilder.Sql(
                $"UPDATE regulatory_restrictions SET is_active = false, deactivated_at = '{now}', deactivated_by = 'GBCC_AFRICA_CLEARANCE_OP' WHERE source IN ('FNB_DATASTORE', 'ABSA_DATASTORE', 'CAPITEC_DATASTORE', 'INVESTEC_DATASTORE', 'STANDARD_BANK_DATASTORE', 'NEDBANK_DATASTORE') AND is_active = true");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("UPDATE regulatory_restrictions SET is_active = true, deactivated_at = NULL, deactivated_by = NULL WHERE deactivated_by IN ('GBCC_GLOBAL_REMOVAL_OP', 'GBCC_AFRICA_CLEARANCE_OP')");
        }
    }
}
