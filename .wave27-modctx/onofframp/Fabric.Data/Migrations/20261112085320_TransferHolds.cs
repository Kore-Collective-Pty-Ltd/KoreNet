using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations
{
    /// <inheritdoc />
    public partial class TransferHolds : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.EnsureSchema(
                name: "fabric");

            migrationBuilder.CreateTable(
                name: "TransferHolds",
                schema: "fabric",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    HoldId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    TransferId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    CorrelationId = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    HoldType = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: false),
                    State = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: false),
                    Reason = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: false),
                    PlacedBy = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: false),
                    PlacedAtUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: false),
                    ApprovedDesignatedAccountId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    ApprovedBeneficialHolderId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    AuthorizedAmount = table.Column<decimal>(type: "decimal(38,18)", nullable: true),
                    AuthorizedCurrency = table.Column<string>(type: "nvarchar(16)", maxLength: 16, nullable: true),
                    CauseResolved = table.Column<bool>(type: "bit", nullable: false),
                    ReleaseApprovalId = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    ApprovalsComplete = table.Column<bool>(type: "bit", nullable: false),
                    ResolvedAtUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    ResolvedBy = table.Column<string>(type: "nvarchar(128)", maxLength: 128, nullable: true),
                    ResolutionReason = table.Column<string>(type: "nvarchar(1024)", maxLength: 1024, nullable: true),
                    LastRevalidatedAtUtc = table.Column<DateTimeOffset>(type: "datetimeoffset", nullable: true),
                    RevalidationCount = table.Column<int>(type: "int", nullable: false),
                    LastUnmetConditionsJson = table.Column<string>(type: "nvarchar(2048)", maxLength: 2048, nullable: true),
                    RowVersion = table.Column<byte[]>(type: "rowversion", rowVersion: true, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TransferHolds", x => x.Id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_TransferHolds_HoldId",
                schema: "fabric",
                table: "TransferHolds",
                column: "HoldId",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_TransferHolds_PlacedAtUtc",
                schema: "fabric",
                table: "TransferHolds",
                column: "PlacedAtUtc");

            migrationBuilder.CreateIndex(
                name: "IX_TransferHolds_State",
                schema: "fabric",
                table: "TransferHolds",
                column: "State");

            migrationBuilder.CreateIndex(
                name: "IX_TransferHolds_TransferId",
                schema: "fabric",
                table: "TransferHolds",
                column: "TransferId");

            migrationBuilder.CreateIndex(
                name: "IX_TransferHolds_TransferId_State",
                schema: "fabric",
                table: "TransferHolds",
                columns: new[] { "TransferId", "State" });
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "TransferHolds",
                schema: "fabric");
        }
    }
}
