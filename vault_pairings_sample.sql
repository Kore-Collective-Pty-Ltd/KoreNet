-- Vault Bank Account Pairings - Insert Statements
-- Generated: 2025-11-17T18:04:10.137895
--
-- NOTE: These sample pairings are for the 33 Investec SA accounts created on
-- 2025-11-17.  For institutional vaults at other banks (Kasikorn, Bank of
-- China, Bangkok Bank, Westpac, Minsheng) the pairing script now resolves the
-- correct bank from the institutional_vaults/*.json configs via the
-- INSTITUTIONAL_VAULT_REGISTRY instead of hardcoding Investec defaults.
-- See Scripts/complete_vault_pairing_and_deliverables.py for the updated logic.

INSERT INTO "BankAccountPairings" (
  "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
  "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
  "IsActive", "CreatedAt", "LastModified",
  "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
  "CollateralAccountType", "NostroAccountReference",
  "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
  "MoneyCreationEnabled", "GoldCertificatesEnabled"
) VALUES (
  'PAIR-6B8DCD48331B6DB0', 'KORE-VLT-0500F3DD-0D61', 'Investec Bank Limited',
  'IVESZAJJ', '', '',
  '7795487888', 'bryan-maiden,general-benjii',
  'SOUTH_AFRICA', true,
  '2025-11-17T18:04:10.106377', '2025-11-17T18:04:10.106434',
  false,
  true,
  false,
  '', 'INVESTEC-7795487888',
  true,
  true,
  true,
  true,
  true
);

INSERT INTO "BankAccountPairings" (
  "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
  "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
  "IsActive", "CreatedAt", "LastModified",
  "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
  "CollateralAccountType", "NostroAccountReference",
  "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
  "MoneyCreationEnabled", "GoldCertificatesEnabled"
) VALUES (
  'PAIR-119202380CBD5A28', 'KORE-VLT-0579F583-064D', 'Investec Bank Limited',
  'IVESZAJJ', '', '',
  '7778979940', 'bryan-maiden,general-benjii',
  'SOUTH_AFRICA', true,
  '2025-11-17T18:04:10.107486', '2025-11-17T18:04:10.107493',
  false,
  true,
  false,
  '', 'INVESTEC-7778979940',
  true,
  true,
  true,
  true,
  true
);

INSERT INTO "BankAccountPairings" (
  "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
  "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
  "IsActive", "CreatedAt", "LastModified",
  "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
  "CollateralAccountType", "NostroAccountReference",
  "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
  "MoneyCreationEnabled", "GoldCertificatesEnabled"
) VALUES (
  'PAIR-9FDEF9EF719A4452', 'KORE-VLT-014A80F7-0E87', 'Investec Bank Limited',
  'IVESZAJJ', '', '',
  '9022788817', 'bryan-maiden,general-benjii',
  'SOUTH_AFRICA', true,
  '2025-11-17T18:04:10.108404', '2025-11-17T18:04:10.108410',
  false,
  true,
  false,
  '', 'INVESTEC-9022788817',
  true,
  true,
  true,
  true,
  true
);

INSERT INTO "BankAccountPairings" (
  "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
  "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
  "IsActive", "CreatedAt", "LastModified",
  "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
  "CollateralAccountType", "NostroAccountReference",
  "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
  "MoneyCreationEnabled", "GoldCertificatesEnabled"
) VALUES (
  'PAIR-BF56711C7F5D8D29', 'KORE-VLT-0210CA95-1079', 'Investec Bank Limited',
  'IVESZAJJ', '', '',
  '9077700620', 'bryan-maiden,general-benjii',
  'SOUTH_AFRICA', true,
  '2025-11-17T18:04:10.109411', '2025-11-17T18:04:10.109418',
  false,
  true,
  false,
  '', 'INVESTEC-9077700620',
  true,
  true,
  true,
  true,
