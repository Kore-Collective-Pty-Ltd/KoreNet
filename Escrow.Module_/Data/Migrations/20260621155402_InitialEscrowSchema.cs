using System;
using System.Collections.Generic;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Escrow.Module.Data.Migrations
{
    /// <inheritdoc />
    public partial class InitialEscrowSchema : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "escrow");

            migrationBuilder.CreateTable(
                name: "anchors",
                schema: "escrow",
                columns: table => new
                {
                    AnchorId = table.Column<string>(type: "text", nullable: false),
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    Chain = table.Column<string>(type: "text", nullable: false),
                    TxHash = table.Column<string>(type: "text", nullable: false),
                    BlockNumber = table.Column<string>(type: "text", nullable: false),
                    ContractAddress = table.Column<string>(type: "text", nullable: false),
                    AnchoredAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_anchors", x => x.AnchorId);
                });

            migrationBuilder.CreateTable(
                name: "conditions",
                schema: "escrow",
                columns: table => new
                {
                    ConditionId = table.Column<string>(type: "text", nullable: false),
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    ConditionType = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    VerificationMethod = table.Column<string>(type: "text", nullable: false),
                    IsMet = table.Column<bool>(type: "boolean", nullable: false),
                    VerifiedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    VerifierId = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_conditions", x => x.ConditionId);
                });

            migrationBuilder.CreateTable(
                name: "disputes",
                schema: "escrow",
                columns: table => new
                {
                    DisputeId = table.Column<string>(type: "text", nullable: false),
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    DisputeType = table.Column<string>(type: "text", nullable: false),
                    DisputerId = table.Column<string>(type: "text", nullable: false),
                    Description = table.Column<string>(type: "text", nullable: false),
                    Evidence = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    Resolution = table.Column<string>(type: "text", nullable: true),
                    RaisedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ResolvedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_disputes", x => x.DisputeId);
                });

            migrationBuilder.CreateTable(
                name: "escrows",
                schema: "escrow",
                columns: table => new
                {
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    EscrowType = table.Column<string>(type: "text", nullable: false),
                    EscrowAddress = table.Column<string>(type: "text", nullable: false),
                    PayerId = table.Column<string>(type: "text", nullable: false),
                    PayeeId = table.Column<string>(type: "text", nullable: false),
                    Amount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    Currency = table.Column<string>(type: "text", nullable: false),
                    Status = table.Column<string>(type: "text", nullable: false),
                    FundedAmount = table.Column<decimal>(type: "numeric(38,18)", precision: 38, scale: 18, nullable: false),
                    RequiredSignatures = table.Column<int>(type: "integer", nullable: false),
                    CurrentSignatures = table.Column<int>(type: "integer", nullable: false),
                    Signers = table.Column<List<string>>(type: "text[]", nullable: false),
                    CreatedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    ExpiryDate = table.Column<DateTime>(type: "timestamp with time zone", nullable: true),
                    Description = table.Column<string>(type: "text", nullable: true),
                    TxHash = table.Column<string>(type: "text", nullable: true),
                    AnchorHash = table.Column<string>(type: "text", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_escrows", x => x.EscrowId);
                });

            migrationBuilder.CreateTable(
                name: "signatures",
                schema: "escrow",
                columns: table => new
                {
                    SignatureId = table.Column<string>(type: "text", nullable: false),
                    EscrowId = table.Column<string>(type: "text", nullable: false),
                    SignerId = table.Column<string>(type: "text", nullable: false),
                    Signature = table.Column<string>(type: "text", nullable: false),
                    SignatureType = table.Column<string>(type: "text", nullable: false),
                    SignedAt = table.Column<DateTime>(type: "timestamp with time zone", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_signatures", x => x.SignatureId);
                });

            migrationBuilder.CreateIndex(
                name: "IX_anchors_EscrowId",
                schema: "escrow",
                table: "anchors",
                column: "EscrowId");

            migrationBuilder.CreateIndex(
                name: "IX_conditions_EscrowId",
                schema: "escrow",
                table: "conditions",
                column: "EscrowId");

            migrationBuilder.CreateIndex(
                name: "IX_disputes_EscrowId",
                schema: "escrow",
                table: "disputes",
                column: "EscrowId");

            migrationBuilder.CreateIndex(
                name: "IX_escrows_CreatedAt",
                schema: "escrow",
                table: "escrows",
                column: "CreatedAt");

            migrationBuilder.CreateIndex(
                name: "IX_escrows_PayeeId",
                schema: "escrow",
                table: "escrows",
                column: "PayeeId");

            migrationBuilder.CreateIndex(
                name: "IX_escrows_PayerId",
                schema: "escrow",
                table: "escrows",
                column: "PayerId");

            migrationBuilder.CreateIndex(
                name: "IX_escrows_Status",
                schema: "escrow",
                table: "escrows",
                column: "Status");

            migrationBuilder.CreateIndex(
                name: "IX_signatures_EscrowId",
                schema: "escrow",
                table: "signatures",
                column: "EscrowId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "anchors",
                schema: "escrow");

            migrationBuilder.DropTable(
                name: "conditions",
                schema: "escrow");

            migrationBuilder.DropTable(
                name: "disputes",
                schema: "escrow");

            migrationBuilder.DropTable(
                name: "escrows",
                schema: "escrow");

            migrationBuilder.DropTable(
                name: "signatures",
                schema: "escrow");
        }
    }
}
