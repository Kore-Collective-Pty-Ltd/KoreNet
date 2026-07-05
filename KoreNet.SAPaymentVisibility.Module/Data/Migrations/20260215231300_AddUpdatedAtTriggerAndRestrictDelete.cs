using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace KoreNet.SAPaymentVisibility.Module.Data.Migrations
{
    public partial class AddUpdatedAtTriggerAndRestrictDelete : Migration
    {
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_state_transitions_visibility_entries_VisibilityEntryId",
                schema: "sa_visibility",
                table: "state_transitions");

            migrationBuilder.AddForeignKey(
                name: "FK_state_transitions_visibility_entries_VisibilityEntryId",
                schema: "sa_visibility",
                table: "state_transitions",
                column: "VisibilityEntryId",
                principalSchema: "sa_visibility",
                principalTable: "visibility_entries",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);

            migrationBuilder.Sql(@"
CREATE OR REPLACE FUNCTION sa_visibility.set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.""UpdatedAt"" = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgname = 'trg_visibility_entries_updated_at'
    ) THEN
        CREATE TRIGGER trg_visibility_entries_updated_at
            BEFORE UPDATE ON sa_visibility.visibility_entries
            FOR EACH ROW
            EXECUTE FUNCTION sa_visibility.set_updated_at();
    END IF;
END;
$$;
");
        }

        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql(@"
DROP TRIGGER IF EXISTS trg_visibility_entries_updated_at ON sa_visibility.visibility_entries;
DROP FUNCTION IF EXISTS sa_visibility.set_updated_at();
");

            migrationBuilder.DropForeignKey(
                name: "FK_state_transitions_visibility_entries_VisibilityEntryId",
                schema: "sa_visibility",
                table: "state_transitions");

            migrationBuilder.AddForeignKey(
                name: "FK_state_transitions_visibility_entries_VisibilityEntryId",
                schema: "sa_visibility",
                table: "state_transitions",
                column: "VisibilityEntryId",
                principalSchema: "sa_visibility",
                principalTable: "visibility_entries",
                principalColumn: "Id",
                onDelete: ReferentialAction.Cascade);
        }
    }
}
