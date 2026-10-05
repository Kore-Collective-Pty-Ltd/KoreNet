using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddCredentialRegistrySystem : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.RenameColumn(
                name: "Timestamp",
                table: "ULLSnapshots",
                newName: "SnapshotAt");

            migrationBuilder.AddColumn<string>(
                name: "Metadata",
                table: "ULLSnapshots",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "VaultId",
                table: "ULLSnapshots",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "CredentialValue",
                table: "partner_credentials",
                type: "character varying(4096)",
                maxLength: 4096,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(512)",
                oldMaxLength: 512,
                oldNullable: true);

            migrationBuilder.CreateTable(
                name: "card_network_bins",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    bin_number = table.Column<string>(type: "character varying(8)", maxLength: 8, nullable: false),
                    network = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    issuer_ica = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    issuer_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    card_type = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    product_category = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: true),
                    bin_range_start = table.Column<string>(type: "character varying(19)", maxLength: 19, nullable: true),
                    bin_range_end = table.Column<string>(type: "character varying(19)", maxLength: 19, nullable: true),
                    country_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: true),
                    authorized_services = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    activated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    credential_json = table.Column<string>(type: "jsonb", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_card_network_bins", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "credential_registry",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    entity_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    credential_type = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    credential_json = table.Column<string>(type: "jsonb", nullable: false),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    expires_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    issuing_authority = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    regulatory_framework = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true),
                    credential_signature = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_credential_registry", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "entity_credential_maps",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    entity_id = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    entity_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    swift_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: true),
                    ap_number = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: true),
                    has_treasury_license = table.Column<bool>(type: "boolean", nullable: false),
                    has_blockchain_license = table.Column<bool>(type: "boolean", nullable: false),
                    has_clearing_license = table.Column<bool>(type: "boolean", nullable: false),
                    has_sovereignty_registration = table.Column<bool>(type: "boolean", nullable: false),
                    has_cib_code = table.Column<bool>(type: "boolean", nullable: false),
                    has_isin_agency = table.Column<bool>(type: "boolean", nullable: false),
                    has_euroclear_membership = table.Column<bool>(type: "boolean", nullable: false),
                    has_clearstream_membership = table.Column<bool>(type: "boolean", nullable: false),
                    has_card_processor = table.Column<bool>(type: "boolean", nullable: false),
                    card_bin_count = table.Column<int>(type: "integer", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    updated_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_entity_credential_maps", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "swift_bic_configurations",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uuid", nullable: false),
                    swift_bic = table.Column<string>(type: "character varying(11)", maxLength: 11, nullable: false),
                    country_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    institution_code = table.Column<string>(type: "character varying(4)", maxLength: 4, nullable: false),
                    location_code = table.Column<string>(type: "character varying(2)", maxLength: 2, nullable: false),
                    branch_code = table.Column<string>(type: "character varying(3)", maxLength: 3, nullable: false),
                    institution_name = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    city = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: true),
                    address_line1 = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    address_line2 = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: true),
                    postal_code = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: true),
                    is_active = table.Column<bool>(type: "boolean", nullable: false),
                    created_at = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    credential_json = table.Column<string>(type: "jsonb", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_swift_bic_configurations", x => x.id);
                });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "card_network_bins");

            migrationBuilder.DropTable(
                name: "credential_registry");

            migrationBuilder.DropTable(
                name: "entity_credential_maps");

            migrationBuilder.DropTable(
                name: "swift_bic_configurations");

            migrationBuilder.DropColumn(
                name: "Metadata",
                table: "ULLSnapshots");

            migrationBuilder.DropColumn(
                name: "VaultId",
                table: "ULLSnapshots");

            migrationBuilder.RenameColumn(
                name: "SnapshotAt",
                table: "ULLSnapshots",
                newName: "Timestamp");

            migrationBuilder.AlterColumn<string>(
                name: "CredentialValue",
                table: "partner_credentials",
                type: "character varying(512)",
                maxLength: 512,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "character varying(4096)",
                oldMaxLength: 4096,
                oldNullable: true);
        }
    }
}
