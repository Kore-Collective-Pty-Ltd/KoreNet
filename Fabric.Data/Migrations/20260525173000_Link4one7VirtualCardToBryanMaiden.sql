-- Link FNB 4one7 treasury virtual card (CARD-202605210511357075) to bryan@korenet.cloud
-- Evidence: deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260521050407-F37A237D/virtual-card-fnb-4one7-20260521T051134Z.json

MERGE linked_bank_accounts AS t
USING (SELECT 'lba-bryan-4one7-virtual-fnb' AS id) s
ON t.id = s.id
WHEN MATCHED THEN UPDATE SET
    vault_id = 'FNB_ZAR_NOMFC_PRIMARY',
    kore_id = 'bryan@korenet.cloud',
    role = 'virtual_card',
    account_name = 'The 4one7 Movement NPO - FNB Virtual Treasury Card',
    bank_name = 'FNB',
    swift_code = 'FIRNZAJJ',
    account_number = 'CARD-202605210511357075',
    currency = 'ZAR',
    jurisdiction = 'ZA',
    available_balance = 50000000.00,
    pending_balance = 0.00,
    is_reconciled = 1,
    linked_at = CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    linked_by = 'bryan@korenet.cloud'
WHEN NOT MATCHED THEN INSERT (
    id, vault_id, kore_id, role, account_name, bank_name, swift_code,
    account_number, currency, jurisdiction, available_balance, pending_balance,
    is_reconciled, linked_at, linked_by
) VALUES (
    'lba-bryan-4one7-virtual-fnb',
    'FNB_ZAR_NOMFC_PRIMARY',
    'bryan@korenet.cloud',
    'virtual_card',
    'The 4one7 Movement NPO - FNB Virtual Treasury Card',
    'FNB',
    'FIRNZAJJ',
    'CARD-202605210511357075',
    'ZAR',
    'ZA',
    50000000.00,
    0.00,
    1,
    CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    'bryan@korenet.cloud'
);

MERGE [CardRecords] AS t
USING (SELECT 'CARD-202605210511357075' AS [Id]) s
ON t.[Id] = s.[Id]
WHEN MATCHED THEN UPDATE SET
    [CardholderEmail] = 'bryan@korenet.cloud',
    [HolderKoreId] = 'bryan@korenet.cloud',
    [VaultId] = 'FNB_ZAR_NOMFC_PRIMARY',
    [Status] = 'ACTIVE',
    [IsVirtual] = 1,
    [ActivatedAt] = CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    [UpdatedAt] = sysdatetimeoffset(),
    [AuditTrail] = '{"linkSource":"EPR-RB-20260521050407-F37A237D","entity":"The 4one7 Movement NPO","treasuryAccount":"62792142095","linkedTo":"bryan@korenet.cloud"}'
WHEN NOT MATCHED THEN INSERT (
    [Id], [CardNumberHash], [LastFourDigits], [CardBrand], [CardType],
    [VaultId], [CardholderName], [CardholderEmail], [HolderKoreId],
    [Status], [Currency], [IsVirtual], [IsPrimaryFunding],
    [Balance], [AvailableBalance], [PendingBalance],
    [OnlineTransactionsEnabled], [InternationalTransactionsEnabled],
    [ActivatedAt], [CreatedAt], [UpdatedAt], [AuditTrail]
) VALUES (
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
    1,
    1,
    50000000.0,
    50000000.0,
    0.0,
    1,
    1,
    CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    sysdatetimeoffset(),
    sysdatetimeoffset(),
    '{"linkSource":"EPR-RB-20260521050407-F37A237D","entity":"The 4one7 Movement NPO","treasuryAccount":"62792142095","linkedTo":"bryan@korenet.cloud"}'
);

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
    CAST('f47ac10b-58cc-4372-a567-0e02b2c3d479' AS uniqueidentifier),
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
    CAST('2026-05-21T05:11:37Z' AS datetimeoffset),
    CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    sysdatetimeoffset()
WHERE NOT EXISTS (
    SELECT 1 FROM card_issuance.issued_cards
    WHERE processor_card_ref = 'CARD-202605210511357075'
);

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
    'Linked 4one7 NPO virtual treasury card to bryan@korenet.cloud (EPR-RB-20260521050407-F37A237D)',
    CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    CAST('2026-05-21T05:11:40.2151369Z' AS datetimeoffset),
    sysdatetimeoffset()
FROM card_issuance.issued_cards ic
WHERE ic.processor_card_ref = 'CARD-202605210511357075'
  AND NOT EXISTS (
      SELECT 1 FROM card_issuance.vault_instrument_bindings vb
      WHERE vb.vault_id = 'FNB_ZAR_NOMFC_PRIMARY'
        AND vb.issued_card_id = ic.id
        AND vb.kore_id = 'bryan@korenet.cloud'
  );
