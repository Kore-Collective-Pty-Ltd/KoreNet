-- Kore Collective corporate treasury account: ZA (Investec Bank Limited) - completes the 3-region profile
BEGIN;
INSERT INTO public."BankAccountPairings"
 ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
SELECT 'PAIR-BDC16D53F55889CA','VAULT-KORE-TREASURY-ZAR','Investec Bank Limited','IVESZAJJ','','','1092140632','bryan-maiden,david-ford,francis-van-heerden','SOUTH_AFRICA',true,'2026-09-28 16:30:00'::timestamp,'2026-09-28 16:30:00'::timestamp,false,true,false,'CORPORATE_TREASURY','INVESTEC-1092140632',true,true,true,true,true,true
WHERE NOT EXISTS (SELECT 1 FROM public."BankAccountPairings" p WHERE p."Id"='PAIR-BDC16D53F55889CA');
INSERT INTO public."BankConsents"
 ("Id","UserId","ConsentId","Provider","BankName","Scope","Status","ExpiresAt","AdditionalData","CreatedAt","UpdatedAt")
SELECT 'd9282364-c19e-4a29-906a-7aa1ed9388d6'::uuid,'kore-collective','d9282364-c19e-4a29-906a-7aa1ed9388d6','INVESTEC','Investec Bank Limited','accounts balances transactions online_banking api_access treasury_management','ACTIVE',now()+interval '5 years',jsonb_build_object('source','KORE-CORP-TREASURY','account','1092140632','bic','IVESZAJJ','capabilities','["TREASURY_MANAGEMENT","TREASURY_ONLINE"]'),now(),now()
WHERE NOT EXISTS (SELECT 1 FROM public."BankConsents" c WHERE c."Id"='d9282364-c19e-4a29-906a-7aa1ed9388d6'::uuid);
INSERT INTO public."LinkedBankAccounts"
 ("Id","ConsentId","ProviderAccountId","Provider","Name","AccountNumber","SortCode","Iban","Currency","AccountType","AvailableBalance","BookedBalance","LastRefreshedAt","SnapshotData","CreatedAt","UpdatedAt")
SELECT gen_random_uuid(),'d9282364-c19e-4a29-906a-7aa1ed9388d6'::uuid,'1092140632','INVESTEC','Investec Bank Limited 1092140632','1092140632','','','ZAR','CORPORATE_TREASURY',0,0,now(),jsonb_build_object('source','KORE-CORP-TREASURY','onlineBanking',true,'apiAccess',true,'pairingId','PAIR-BDC16D53F55889CA','capabilities','["TREASURY_MANAGEMENT","TREASURY_ONLINE"]'),now(),now()
WHERE NOT EXISTS (SELECT 1 FROM public."LinkedBankAccounts" l WHERE l."Provider"='INVESTEC' AND l."AccountNumber"='1092140632');
COMMIT;
SELECT "Id","SwiftCode","AccountNumber","VaultId","IsClientFacing" FROM public."BankAccountPairings" WHERE "Id"='PAIR-BDC16D53F55889CA';
