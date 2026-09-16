using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Fabric.Data.Migrations.EF
{
    /// <inheritdoc />
    public partial class Link4one7VirtualCardToBryanMaiden : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                INSERT INTO linked_bank_accounts (
                    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
                    account_number, currency, jurisdiction, available_balance, pending_balance,
                    is_reconciled, linked_at, linked_by
                )
                VALUES (
                    'lba-bryan-4one7-virtual-fnb',
                    'FNB_ZAR_NOMFC_PRIMARY',
                    'bryan@korenet.cloud',
                    'virtual_card',
                    'The 4one7 Movement NPO — FNB Virtual Treasury Card',
                    'FNB',
                    'FIRNZAJJ',
                    'CARD-202605210511357075',
                    'ZAR',
                    'ZA',
                    50000000.00,
                    0.00,
                    TRUE,
                    TIMESTAMPTZ '2026-05-21T05:11:40.2151369Z',
                    'bryan@korenet.cloud'
                )
                ON CONFLICT (id) DO UPDATE SET
                    vault_id = EXCLUDED.vault_id,
                    kore_id = EXCLUDED.kore_id,
                    role = EXCLUDED.role,
                    account_name = EXCLUDED.account_name,
                    bank_name = EXCLUDED.bank_name,
                    swift_code = EXCLUDED.swift_code,
                    account_number = EXCLUDED.account_number,
                    currency = EXCLUDED.currency,
                    jurisdiction = EXCLUDED.jurisdiction,
                    available_balance = EXCLUDED.available_balance,
                    pending_balance = EXCLUDED.pending_balance,
                    is_reconciled = EXCLUDED.is_reconciled,
                    linked_at = EXCLUDED.linked_at,
                    linked_by = EXCLUDED.linked_by;
                """);

            migrationBuilder.Sql("""
                INSERT INTO "CardRecords" (
                    "Id", "CardNumberHash", "LastFourDigits", "CardBrand", "CardType",
                    "VaultId", "CardholderName", "CardholderEmail", "HolderKoreId",
                    "Status", "Currency", "IsVirtual", "IsPrimaryFunding",
                    "Balance", "AvailableBalance", "PendingBalance",
                    "OnlineTransactionsEnabled", "InternationalTransactionsEnabled",
                    "ActivatedAt", "CreatedAt", "UpdatedAt", "AuditTrail"
                )
                VALUES (
                    'CARD-202605210511357075',
                    'sha256:4one7-card-ref-v1',
                    '5075',
                    'MASTERCARD',
                    'VIRTUAL',
                    'FNB_ZAR_NOMFC_PRIMARY',
                    'Bryan Wayne Maiden',
                    'bryan@korenet.cloud',
                    'bryan@korenet.cloud',
                    'ACTIVE',
                    'ZAR',
                    TRUE,
                    TRUE,
                    50000000.0,
                    50000000.0,
                    0.0,
                    TRUE,
                    TRUE,
                    TIMESTAMPTZ '2026-05-21T05:11:40.2151369Z',
                    NOW() AT TIME ZONE 'utc',
                    NOW() AT TIME ZONE 'utc',
                    '{"linkSource":"EPR-RB-20260521050407-F37A237D","entity":"The 4one7 Movement NPO","treasuryAccount":"62792142095","linkedTo":"bryan@korenet.cloud"}'
                )
                ON CONFLICT ("Id") DO UPDATE SET
                    "CardholderEmail" = EXCLUDED."CardholderEmail",
                    "HolderKoreId" = EXCLUDED."HolderKoreId",
                    "VaultId" = EXCLUDED."VaultId",
                    "Status" = EXCLUDED."Status",
                    "IsVirtual" = EXCLUDED."IsVirtual",
                    "ActivatedAt" = EXCLUDED."ActivatedAt",
                    "UpdatedAt" = NOW() AT TIME ZONE 'utc',
                    "AuditTrail" = EXCLUDED."AuditTrail";
                """);

            migrationBuilder.Sql("""
                INSERT INTO card_issuance.issued_cards (
                    external_card_id,
                    program_code,
                    processor_card_ref,
                    masked_pan,
                    expiry_mmyy,
                    scheme,
                    product_tier,
                    card_type,
                    lifecycle_status,
                    activation_status,
                    cvv_status,
                    pin_status,
                    cardholder_kore_id,
                    created_at,
                    activated_at,
                    updated_at
                )
                SELECT
                    'f47ac10b-58cc-4372-a567-0e02b2c3d479'::uuid,
                    'FNB_4ONE7_NOMFC_VIRTUAL',
                    'CARD-202605210511357075',
                    '****5075',
                    '1230',
                    'MASTERCARD',
                    'TREASURY_VIRTUAL',
                    'VIRTUAL',
                    'ACTIVE',
                    'ACTIVATED',
                    'PROCESSOR_SIDE_ONLY',
                    'UNKNOWN',
                    'bryan@korenet.cloud',
                    TIMESTAMPTZ '2026-05-21T05:11:37Z',
                    TIMESTAMPTZ '2026-05-21T05:11:40.2151369Z',
                    NOW() AT TIME ZONE 'utc'
                WHERE NOT EXISTS (
                    SELECT 1 FROM card_issuance.issued_cards
                    WHERE processor_card_ref = 'CARD-202605210511357075'
                );
                """);

            migrationBuilder.Sql("""
                INSERT INTO card_issuance.vault_instrument_bindings (
                    vault_id,
                    instrument_type,
                    issued_card_id,
                    binding_state,
                    spending_state,
                    liquidity_direction,
                    kore_id,
                    authorized_by,
                    authorization_notes,
                    created_at,
                    activated_at,
                    updated_at
                )
                SELECT
                    'FNB_ZAR_NOMFC_PRIMARY',
                    'CARD',
                    ic.id,
                    'ACTIVE_BOUND',
                    'ALLOW',
                    'VAULT_ONLY',
                    'bryan@korenet.cloud',
                    'bryan@korenet.cloud',
                    'Linked 4one7 NPO virtual treasury card to bryan@korenet.cloud',
                    TIMESTAMPTZ '2026-05-21T05:11:40.2151369Z',
                    TIMESTAMPTZ '2026-05-21T05:11:40.2151369Z',
                    NOW() AT TIME ZONE 'utc'
                FROM card_issuance.issued_cards ic
                WHERE ic.processor_card_ref = 'CARD-202605210511357075'
                  AND NOT EXISTS (
                      SELECT 1 FROM card_issuance.vault_instrument_bindings vb
                      WHERE vb.vault_id = 'FNB_ZAR_NOMFC_PRIMARY'
                        AND vb.issued_card_id = ic.id
                        AND vb.kore_id = 'bryan@korenet.cloud'
                  );
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.Sql("""
                DELETE FROM card_issuance.vault_instrument_bindings
                WHERE vault_id = 'FNB_ZAR_NOMFC_PRIMARY'
                  AND kore_id = 'bryan@korenet.cloud'
                  AND issued_card_id IN (
                      SELECT id FROM card_issuance.issued_cards
                      WHERE processor_card_ref = 'CARD-202605210511357075'
                  );
                """);

            migrationBuilder.Sql("""
                DELETE FROM card_issuance.issued_cards
                WHERE processor_card_ref = 'CARD-202605210511357075'
                  AND cardholder_kore_id = 'bryan@korenet.cloud';
                """);

            migrationBuilder.Sql("""
                DELETE FROM "CardRecords" WHERE "Id" = 'CARD-202605210511357075';
                """);

            migrationBuilder.Sql("""
                DELETE FROM linked_bank_accounts WHERE id = 'lba-bryan-4one7-virtual-fnb';
                """);
        }
    }
}
