using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddBlackscreenAttestations : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "BlackscreenAttestations",
                columns: table => new
                {
                    AttestationId   = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false),
                    KoreId          = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    Uetr            = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false, defaultValue: ""),
                    Trn             = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    SourceModule    = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    Environment     = table.Column<string>(type: "character varying(20)",  maxLength: 20,  nullable: false, defaultValue: ""),
                    CanonicalHash   = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false),
                    ArtifactHash    = table.Column<string>(type: "character varying(200)", maxLength: 200, nullable: false, defaultValue: ""),
                    Signature       = table.Column<string>(type: "character varying(1000)", maxLength: 1000, nullable: false, defaultValue: ""),
                    SignatureKeyId  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: false, defaultValue: ""),
                    GeneratedAt     = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    RegisteredAt    = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    KipAnchorId     = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    UllAnchorId     = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    KesfContractId  = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    EscrowContractId= table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    OrchestratorWorkflowId = table.Column<string>(type: "character varying(100)", maxLength: 100, nullable: true),
                    AccountContextJson = table.Column<string>(type: "text", nullable: true),
                    LayoutVersion   = table.Column<string>(type: "character varying(20)",  maxLength: 20,  nullable: false, defaultValue: "v1"),
                    TrustProfile    = table.Column<string>(type: "character varying(50)",  maxLength: 50,  nullable: false, defaultValue: "kore")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_BlackscreenAttestations", x => x.AttestationId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_BlackscreenAttestations_KoreId",
                table: "BlackscreenAttestations",
                column: "KoreId");

            migrationBuilder.CreateIndex(
                name: "IX_BlackscreenAttestations_Uetr",
                table: "BlackscreenAttestations",
                column: "Uetr");

            migrationBuilder.CreateIndex(
                name: "IX_BlackscreenAttestations_RegisteredAt",
                table: "BlackscreenAttestations",
                column: "RegisteredAt");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "BlackscreenAttestations");
        }
    }
}
