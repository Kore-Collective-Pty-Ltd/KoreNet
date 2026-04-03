using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Sentinel.Escalation.Module.Migrations
{
    /// <inheritdoc />
    public partial class PendingModelSync_SentinelDbContext : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // PostgreSQL cannot implicitly cast text/nvarchar to jsonb — use explicit USING clause.
            migrationBuilder.Sql(@"
                ALTER TABLE ""SentinelEscalationEvents""
                    ALTER COLUMN ""RequestPayloadJson"" TYPE jsonb USING ""RequestPayloadJson""::jsonb,
                    ALTER COLUMN ""EvidenceJson"" TYPE jsonb USING ""EvidenceJson""::jsonb;
                ALTER TABLE ""SentinelCases""
                    ALTER COLUMN ""RiskFlagsJson"" TYPE jsonb USING ""RiskFlagsJson""::jsonb,
                    ALTER COLUMN ""LastEvidenceJson"" TYPE jsonb USING ""LastEvidenceJson""::jsonb,
                    ALTER COLUMN ""EvidencePackUrisJson"" TYPE jsonb USING ""EvidencePackUrisJson""::jsonb,
                    ALTER COLUMN ""AckTypesSeenJson"" TYPE jsonb USING ""AckTypesSeenJson""::jsonb;
            ");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<string>(
                name: "RequestPayloadJson",
                table: "SentinelEscalationEvents",
                type: "nvarchar(max)",
                nullable: true,
                oldClrType: typeof(string),
                oldType: "jsonb",
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "EvidenceJson",
                table: "SentinelEscalationEvents",
                type: "nvarchar(max)",
                nullable: true,
                oldClrType: typeof(string),
                oldType: "jsonb",
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "RiskFlagsJson",
                table: "SentinelCases",
                type: "nvarchar(max)",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "jsonb");

            migrationBuilder.AlterColumn<string>(
                name: "LastEvidenceJson",
                table: "SentinelCases",
                type: "nvarchar(max)",
                nullable: true,
                oldClrType: typeof(string),
                oldType: "jsonb",
                oldNullable: true);

            migrationBuilder.AlterColumn<string>(
                name: "EvidencePackUrisJson",
                table: "SentinelCases",
                type: "nvarchar(max)",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "jsonb");

            migrationBuilder.AlterColumn<string>(
                name: "AckTypesSeenJson",
                table: "SentinelCases",
                type: "nvarchar(max)",
                nullable: false,
                oldClrType: typeof(string),
                oldType: "jsonb");
        }
    }
}
