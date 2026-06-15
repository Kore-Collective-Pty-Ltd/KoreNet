using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    public partial class SeedJpmUsaFedOfacRestrictions : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            var now = new DateTime(2026, 2, 6, 22, 37, 0, DateTimeKind.Utc);

            // ========== JPM_DATASTORE restrictions ==========
            // JPMorgan Chase bank-level restrictions for KoreNet entities

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "BWM-001", "REGULATORY_HOLD", "Fedwire IMAD/OMAD direction channel block - high-value transfer pattern analysis", now, "JPM_DATASTORE", true, "JPM-REG-2026-BWM001", "IMAD-20260206-BWM001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "KC-001", "REGULATORY_HOLD", "Cross-border correspondent banking review - USD clearing channel", now, "JPM_DATASTORE", true, "JPM-REG-2026-KC001", "IMAD-20260206-KC001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "KORENET-001", "REGULATORY_HOLD", "Payment system operator review - Fedwire access and CHIPS clearing", now, "JPM_DATASTORE", true, "JPM-REG-2026-KORENET001", "IMAD-20260206-KORENET001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "KORECHAIN-001", "SETTLEMENT_BLOCK", "Digital asset custody settlement block - OCC compliance review", now, "JPM_DATASTORE", true, "JPM-OCC-2026-KORECHAIN001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "AM-001", "TREASURY_RESTRICTION", "Treasury operations review - high-value USD wire pattern", now, "JPM_DATASTORE", true, "JPM-TREAS-2026-AM001", "IMAD-20260206-AM001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "4ONE7-001", "AML_HOLD", "Corporate AML review - holding company USD transactions", now, "JPM_DATASTORE", true, "JPM-AML-2026-4ONE7001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "BFJ-001", "AML_HOLD", "Corporate AML review - consulting services USD flows", now, "JPM_DATASTORE", true, "JPM-AML-2026-BFJ001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "PM-001", "SANCTIONS_HOLD", "PEP screening - foreign prominent public figure USD account review", now, "JPM_DATASTORE", true, "JPM-PEP-2026-PM001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "CR-001", "SANCTIONS_HOLD", "PEP screening - Head of State USD account review", now, "JPM_DATASTORE", true, "JPM-PEP-2026-CR001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "EN-001", "SANCTIONS_HOLD", "PEP screening - Central Bank Official USD account review", now, "JPM_DATASTORE", true, "JPM-PEP-2026-EN001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "LK-001", "SANCTIONS_HOLD", "PEP screening - Governor USD account review", now, "JPM_DATASTORE", true, "JPM-PEP-2026-LK001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "EDG-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-EDG001", "IMAD-20260206-EDG001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "DT-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-DT001", "IMAD-20260206-DT001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "MP-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-MP001", "IMAD-20260206-MP001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "PS-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-PS001", "IMAD-20260206-PS001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "JL-001", "SOFT_LOCK", "Fedwire direction channel review - logistics transaction pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-JL001", "IMAD-20260206-JL001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "FVH-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-FVH001", "IMAD-20260206-FVH001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "TMM-001", "SOFT_LOCK", "Fedwire direction channel review - cross-border transfer pattern", now, "JPM_DATASTORE", true, "JPM-FW-2026-TMM001", "IMAD-20260206-TMM001" });

            // ========== FED_DATASTORE restrictions (additional) ==========
            // Federal Reserve restrictions for entities not yet covered

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "BWM-001", "REGULATORY_HOLD", "Federal Reserve cross-border wire review - high-value transfers flagged", now, "FED_DATASTORE", true, "FED-REG-2026-BWM001", "OMAD-20260206-BWM001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "AM-001", "REGULATORY_HOLD", "Federal Reserve USD clearing review - treasury operations", now, "FED_DATASTORE", true, "FED-REG-2026-AM001", "OMAD-20260206-AM001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "4ONE7-001", "REGULATORY_HOLD", "Federal Reserve corporate review - holding company Fedwire access", now, "FED_DATASTORE", true, "FED-REG-2026-4ONE7001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "BFJ-001", "REGULATORY_HOLD", "Federal Reserve corporate review - consulting services Fedwire access", now, "FED_DATASTORE", true, "FED-REG-2026-BFJ001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "KORECHAIN-001", "REGULATORY_HOLD", "Federal Reserve digital asset service provider review - CHIPS access", now, "FED_DATASTORE", true, "FED-REG-2026-KORECHAIN001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "PM-001", "REGULATORY_HOLD", "Federal Reserve PEP review - foreign prominent public figure", now, "FED_DATASTORE", true, "FED-PEP-2026-PM001", null });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference", "fedwire_ref" },
                values: new object[] { Guid.NewGuid(), "CR-001", "REGULATORY_HOLD", "Federal Reserve PEP review - Head of State", now, "FED_DATASTORE", true, "FED-PEP-2026-CR001", null });

            // ========== OFAC_SDN_LIST restrictions (additional) ==========
            // OFAC sanctions restrictions for entities not yet covered

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "KORENET-001", "SANCTIONS_HOLD", "OFAC payment system operator screening - SDN list review", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "4ONE7-001", "SANCTIONS_HOLD", "OFAC corporate screening - holding company SDN review", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "BFJ-001", "SANCTIONS_HOLD", "OFAC corporate screening - consulting services SDN review", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "AM-001", "SANCTIONS_HOLD", "OFAC individual screening - cross-border transaction review", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "EN-001", "SANCTIONS_HOLD", "OFAC PEP screening - Central Bank Official", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "LK-001", "SANCTIONS_HOLD", "OFAC PEP screening - Governor", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "FVH-001", "SANCTIONS_HOLD", "OFAC screening - cross-border transaction pattern review", now, "OFAC_SDN_LIST", true, "SDN" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "sanctions_program" },
                values: new object[] { Guid.NewGuid(), "TMM-001", "SANCTIONS_HOLD", "OFAC screening - cross-border transaction pattern review", now, "OFAC_SDN_LIST", true, "SDN" });

            // ========== WELLS_FARGO_DATASTORE restrictions (USA bank) ==========

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KC-001", "REGULATORY_HOLD", "Corporate banking review - high-value cross-border USD transfers", now, "WELLS_FARGO_DATASTORE", true, "WF-REG-2026-KC001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KORENET-001", "REGULATORY_HOLD", "Payment system operator review - ACH/wire clearing access", now, "WELLS_FARGO_DATASTORE", true, "WF-REG-2026-KORENET001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "BWM-001", "SOFT_LOCK", "Cross-border transfer pattern analysis - high-value wire review", now, "WELLS_FARGO_DATASTORE", true, "WF-CBT-2026-BWM001" });

            // ========== CITI_DATASTORE restrictions (USA bank) ==========

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KC-001", "COMPLIANCE_HOLD", "Trust accounting compliance review - correspondent banking", now, "CITI_DATASTORE", true, "CITI-COMP-2026-KC001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KORENET-001", "COMPLIANCE_HOLD", "Payment system operator compliance review - provisional credit review", now, "CITI_DATASTORE", true, "CITI-COMP-2026-KORENET001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "BWM-001", "TREASURY_RESTRICTION", "Treasury operations review - high-value USD transfers flagged", now, "CITI_DATASTORE", true, "CITI-TREAS-2026-BWM001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KORECHAIN-001", "COMPLIANCE_HOLD", "Digital asset custody compliance review - OCC guidance", now, "CITI_DATASTORE", true, "CITI-COMP-2026-KORECHAIN001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "AM-001", "SOFT_LOCK", "Cross-border transaction review - USD clearing pattern analysis", now, "CITI_DATASTORE", true, "CITI-CBT-2026-AM001" });

            // ========== OCC_DATASTORE restrictions (USA regulator) ==========

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KORENET-001", "REGULATORY_HOLD", "OCC national bank supervision review - payment system access", now, "OCC_DATASTORE", true, "OCC-SUP-2026-KORENET001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KC-001", "REGULATORY_HOLD", "OCC corporate banking supervision - correspondent banking review", now, "OCC_DATASTORE", true, "OCC-SUP-2026-KC001" });

            migrationBuilder.InsertData(
                table: "regulatory_restrictions",
                columns: new[] { "restriction_id", "entity_id", "restriction_type", "reason", "created_at", "source", "is_active", "regulatory_reference" },
                values: new object[] { Guid.NewGuid(), "KORECHAIN-001", "REGULATORY_HOLD", "OCC digital asset custody supervision - interpretive letter review", now, "OCC_DATASTORE", true, "OCC-DIG-2026-KORECHAIN001" });
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("DELETE FROM regulatory_restrictions WHERE source IN ('JPM_DATASTORE', 'WELLS_FARGO_DATASTORE', 'CITI_DATASTORE', 'OCC_DATASTORE') AND created_at >= '2026-02-06T22:37:00Z'");
            migrationBuilder.Sql("DELETE FROM regulatory_restrictions WHERE source IN ('FED_DATASTORE', 'OFAC_SDN_LIST') AND created_at >= '2026-02-06T22:37:00Z'");
        }
    }
}
