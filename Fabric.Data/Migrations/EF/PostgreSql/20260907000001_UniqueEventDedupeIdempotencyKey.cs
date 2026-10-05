using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class UniqueEventDedupeIdempotencyKey : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // IngestEvent reads event_dedupe by IdempotencyKey and inserts if absent. Without a
            // unique index on that column the two steps race: DedupeHash is derived from
            // EventType/KoreId/CorrelationId, so it cannot separate two deliveries that share a
            // key but differ in CorrelationId.
            migrationBuilder.DropIndex(
                name: "IX_event_dedupe_IdempotencyKey",
                schema: "ops",
                table: "event_dedupe");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_IdempotencyKey",
                schema: "ops",
                table: "event_dedupe",
                column: "IdempotencyKey",
                unique: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_event_dedupe_IdempotencyKey",
                schema: "ops",
                table: "event_dedupe");

            migrationBuilder.CreateIndex(
                name: "IX_event_dedupe_IdempotencyKey",
                schema: "ops",
                table: "event_dedupe",
                column: "IdempotencyKey");
        }
    }
}
