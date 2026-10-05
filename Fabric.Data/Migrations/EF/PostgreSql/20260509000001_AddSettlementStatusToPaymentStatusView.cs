using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF.PostgreSql
{
    /// <inheritdoc />
    public partial class AddSettlementStatusToPaymentStatusView : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            // settlement.payment_status_view exists in the EF model with settlement_status,
            // latest_ack_status, hold_code, customer_visible, and funds_available columns,
            // but the live table was created before these columns were added to the entity.
            // Using ADD COLUMN IF NOT EXISTS so this migration is safe to apply to any
            // environment regardless of which columns were already backfilled manually.

            migrationBuilder.Sql("""
                ALTER TABLE settlement.payment_status_view
                    ADD COLUMN IF NOT EXISTS settlement_status  character varying(30)  NULL,
                    ADD COLUMN IF NOT EXISTS latest_ack_status  character varying(30)  NULL,
                    ADD COLUMN IF NOT EXISTS hold_code          character varying(50)  NULL,
                    ADD COLUMN IF NOT EXISTS customer_visible   boolean                NOT NULL DEFAULT FALSE,
                    ADD COLUMN IF NOT EXISTS funds_available    boolean                NOT NULL DEFAULT FALSE;
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                ALTER TABLE settlement.payment_status_view
                    DROP COLUMN IF EXISTS settlement_status,
                    DROP COLUMN IF EXISTS latest_ack_status,
                    DROP COLUMN IF EXISTS hold_code,
                    DROP COLUMN IF EXISTS customer_visible,
                    DROP COLUMN IF EXISTS funds_available;
                """);
        }
    }
}
