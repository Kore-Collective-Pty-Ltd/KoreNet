using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class AddGenesisAnchors : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "genesis_anchors",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    epoch_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    state = table.Column<string>(type: "character varying(32)", maxLength: 32, nullable: false),
                    anchored_at_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    anchor_json = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_genesis_anchors", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_genesis_anchors_epoch_id",
                table: "genesis_anchors",
                column: "epoch_id",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_genesis_anchors_state_anchored_at",
                table: "genesis_anchors",
                columns: new[] { "state", "anchored_at_utc" });

            migrationBuilder.CreateTable(
                name: "genesis_audit_logs",
                columns: table => new
                {
                    id = table.Column<long>(type: "bigint", nullable: false)
                        .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                    epoch_id = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                    timestamp_utc = table.Column<DateTime>(type: "timestamp with time zone", nullable: false),
                    entry_json = table.Column<string>(type: "text", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_genesis_audit_logs", x => x.id);
                });

            migrationBuilder.CreateIndex(
                name: "IX_genesis_audit_logs_epoch_id",
                table: "genesis_audit_logs",
                column: "epoch_id");

            migrationBuilder.CreateIndex(
                name: "IX_genesis_audit_logs_timestamp_utc",
                table: "genesis_audit_logs",
                column: "timestamp_utc");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(name: "genesis_audit_logs");
            migrationBuilder.DropTable(name: "genesis_anchors");
        }
    }
}
