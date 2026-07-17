using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <summary>
    /// Migration to add missing columns to KRPT and Sentinel tables.
    /// These columns were defined in the entity classes but were missing from the initial migration SQL.
    /// </summary>
    public partial class AddMissingKRPTAndSentinelColumns : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // Add missing columns to krpt_triggers
            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "krpt_triggers",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "source_system",
                table: "krpt_triggers",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            // Add missing columns to krpt_events
            migrationBuilder.AddColumn<string>(
                name: "archive_reason",
                table: "krpt_events",
                type: "character varying(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "source_system",
                table: "krpt_events",
                type: "character varying(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "krpt_events",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "error_message",
                table: "krpt_events",
                type: "character varying(2000)",
                maxLength: 2000,
                nullable: true);

            // Add missing columns to krpt_queue
            migrationBuilder.AddColumn<string>(
                name: "archive_reason",
                table: "krpt_queue",
                type: "character varying(500)",
                maxLength: 500,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "payload_json",
                table: "krpt_queue",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "krpt_queue",
                type: "text",
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "last_error",
                table: "krpt_queue",
                type: "character varying(2000)",
                maxLength: 2000,
                nullable: true);

            // Add missing columns to sentinel_operators
            migrationBuilder.AddColumn<string>(
                name: "metadata",
                table: "sentinel_operators",
                type: "text",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            // Remove columns from sentinel_operators
            migrationBuilder.DropColumn(name: "metadata", table: "sentinel_operators");

            // Remove columns from krpt_queue
            migrationBuilder.DropColumn(name: "last_error", table: "krpt_queue");
            migrationBuilder.DropColumn(name: "metadata", table: "krpt_queue");
            migrationBuilder.DropColumn(name: "payload_json", table: "krpt_queue");
            migrationBuilder.DropColumn(name: "archive_reason", table: "krpt_queue");

            // Remove columns from krpt_events
            migrationBuilder.DropColumn(name: "error_message", table: "krpt_events");
            migrationBuilder.DropColumn(name: "metadata", table: "krpt_events");
            migrationBuilder.DropColumn(name: "source_system", table: "krpt_events");
            migrationBuilder.DropColumn(name: "archive_reason", table: "krpt_events");

            // Remove columns from krpt_triggers
            migrationBuilder.DropColumn(name: "source_system", table: "krpt_triggers");
            migrationBuilder.DropColumn(name: "metadata", table: "krpt_triggers");
        }
    }
}
