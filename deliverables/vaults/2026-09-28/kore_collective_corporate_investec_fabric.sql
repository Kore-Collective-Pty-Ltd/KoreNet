-- Kore Collective corporate treasury accounts: NL + UK (Investec)
BEGIN;
INSERT INTO public."BankAccountPairings"
 ("Id","VaultId","BankName","SwiftCode","RoutingNumber","IBAN","AccountNumber","AuthorizedSigners","Jurisdiction","IsActive","CreatedAt","LastModified","IsGlobalCollateralAccount","IsNostroAccount","IsInfinityAccount","CollateralAccountType","NostroAccountReference","EscrowEnabled","LedgerSyncEnabled","STPEnabled","MoneyCreationEnabled","GoldCertificatesEnabled","IsClientFacing")
SELECT * FROM (VALUES
 ('PAIR-50B94AAEE46172B4','VAULT-KORE-TREASURY-EUR','Investec Bank N.V.','INVENL2X','','NL53INVE1070313920','1070313920','bryan-maiden,david-ford,francis-van-heerden','NETHERLANDS',true,'2026-09-28 16:00:00'::timestamp,'2026-09-28 16:00:00'::timestamp,false,true,false,'CORPORATE_TREASURY','INVESTEC-1070313920',true,true,true,true,true,true),
 ('PAIR-79248E95ADF3530F','VAULT-KORE-TREASURY-GBP','Investec Bank plc','IVESGB2L','','GB41IVES12345610924564','10924564','bryan-maiden,david-ford,francis-van-heerden','UNITED_KINGDOM',true,'2026-09-28 16:00:00'::timestamp,'2026-09-28 16:00:00'::timestamp,false,true,false,'CORPORATE_TREASURY_WEALTH','INVESTEC-10924564',true,true,true,true,true,true)
) v WHERE NOT EXISTS (SELECT 1 FROM public."BankAccountPairings" p WHERE p."Id"=v.column1);
INSERT INTO public."BankConsents"
 ("Id","UserId","ConsentId","Provider","BankName","Scope","Status","ExpiresAt","AdditionalData","CreatedAt","UpdatedAt")
SELECT * FROM (VALUES
 ('1da8a09f-0b22-4287-ad42-18567decf98d'::uuid,'kore-collective','1da8a09f-0b22-4287-ad42-18567decf98d','INVESTEC','Investec Bank N.V.','accounts balances transactions online_banking api_access treasury_management','ACTIVE',now()+interval '5 years',jsonb_build_object('source','KORE-CORP-TREASURY','account','1070313920','bic','INVENL2X','capabilities','["TREASURY_MANAGEMENT"]'),now(),now()),
 ('bca16690-2635-4141-b85b-7a40d91e4900'::uuid,'kore-collective','bca16690-2635-4141-b85b-7a40d91e4900','INVESTEC','Investec Bank plc','accounts balances transactions online_banking api_access treasury_management wealth_management','ACTIVE',now()+interval '5 years',jsonb_build_object('source','KORE-CORP-TREASURY','account','10924564','bic','IVESGB2L','capabilities','["TREASURY_MANAGEMENT","WEALTH_MANAGEMENT"]'),now(),now())
) v WHERE NOT EXISTS (SELECT 1 FROM public."BankConsents" c WHERE c."Id"=v.column1);
INSERT INTO public."LinkedBankAccounts"
 ("Id","ConsentId","ProviderAccountId","Provider","Name","AccountNumber","SortCode","Iban","Currency","AccountType","AvailableBalance","BookedBalance","LastRefreshedAt","SnapshotData","CreatedAt","UpdatedAt")
SELECT * FROM (VALUES
 (gen_random_uuid(),'1da8a09f-0b22-4287-ad42-18567decf98d'::uuid,'1070313920','INVESTEC','Investec Bank N.V. 1070313920','1070313920','','NL53INVE1070313920','EUR','CORPORATE_TREASURY',0,0,now(),jsonb_build_object('source','KORE-CORP-TREASURY','onlineBanking',true,'apiAccess',true,'pairingId','PAIR-50B94AAEE46172B4','capabilities','["TREASURY_MANAGEMENT"]'),now(),now()),
 (gen_random_uuid(),'bca16690-2635-4141-b85b-7a40d91e4900'::uuid,'10924564','INVESTEC','Investec Bank plc 10924564','10924564','123456','GB41IVES12345610924564','GBP','CORPORATE_TREASURY_WEALTH',0,0,now(),jsonb_build_object('source','KORE-CORP-TREASURY','onlineBanking',true,'apiAccess',true,'pairingId','PAIR-79248E95ADF3530F','capabilities','["TREASURY_MANAGEMENT","WEALTH_MANAGEMENT"]'),now(),now())
) v WHERE NOT EXISTS (SELECT 1 FROM public."LinkedBankAccounts" l WHERE l."Provider"='INVESTEC' AND l."AccountNumber"=v.column5);
COMMIT;
SELECT "Id","SwiftCode","AccountNumber","IBAN","VaultId","IsClientFacing" FROM public."BankAccountPairings" WHERE "Id" IN ('PAIR-50B94AAEE46172B4','PAIR-79248E95ADF3530F');
