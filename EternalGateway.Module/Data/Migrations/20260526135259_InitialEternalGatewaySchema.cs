using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace EternalGateway.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialEternalGatewaySchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "Participants",
                columns: table => new
                {
                    ParticipantId = table.Column<Guid>(type: "uuid", nullable: false),
                    SovereignId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    LegalName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    Jurisdiction = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    ParticipantType = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    OidcDiscoveryUrl = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    OidcClientId = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ConstitutionHash = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    RegisteredAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Participants", x => x.ParticipantId);
                });

            migrationBuilder.CreateTable(
                name: "Treaties",
                columns: table => new
                {
                    TreatyId = table.Column<Guid>(type: "uuid", nullable: false),
                    TreatyName = table.Column<string>(type: "character varying(256)", maxLength: 256, nullable: false),
                    ParticipantASovereignId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ParticipantAJurisdiction = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    ParticipantAConstitutionHash = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    ParticipantBSovereignId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    ParticipantBJurisdiction = table.Column<string>(type: "character varying(16)", maxLength: 16, nullable: false),
                    ParticipantBConstitutionHash = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    PermittedScopes = table.Column<string>(type: "character varying(512)", maxLength: 512, nullable: false),
                    RatifiedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    ExpiresAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    WithdrawalNoticeDays = table.Column<int>(type: "integer", nullable: false),
                    Status = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    WithdrawalNoticedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    WithdrawalReason = table.Column<string>(type: "character varying(1024)", maxLength: 1024, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_Treaties", x => x.TreatyId);
                });

            migrationBuilder.CreateTable(
                name: "TreatySignatures",
                columns: table => new
                {
                    SignatureId = table.Column<Guid>(type: "uuid", nullable: false),
                    TreatyId = table.Column<Guid>(type: "uuid", nullable: false),
                    CustodianId = table.Column<string>(type: "character varying(128)", maxLength: 128, nullable: false),
                    Algorithm = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    Signature = table.Column<string>(type: "character varying(4096)", maxLength: 4096, nullable: false),
                    SignedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TreatySignatures", x => x.SignatureId);
                    table.ForeignKey(
                        name: "FK_TreatySignatures_Treaties_TreatyId",
                        column: x => x.TreatyId,
                        principalTable: "Treaties",
                        principalColumn: "TreatyId",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Participants_Jurisdiction",
                table: "Participants",
                column: "Jurisdiction");

            migrationBuilder.CreateIndex(
                name: "IX_Participants_SovereignId",
                table: "Participants",
                column: "SovereignId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_Treaties_ParticipantASovereignId_ParticipantBSovereignId_St~",
                table: "Treaties",
                columns: new[] { "ParticipantASovereignId", "ParticipantBSovereignId", "Status" });

            migrationBuilder.CreateIndex(
                name: "IX_TreatySignatures_TreatyId",
                table: "TreatySignatures",
                column: "TreatyId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "Participants");

            migrationBuilder.DropTable(
                name: "TreatySignatures");

            migrationBuilder.DropTable(
                name: "Treaties");
        }
    }
}
