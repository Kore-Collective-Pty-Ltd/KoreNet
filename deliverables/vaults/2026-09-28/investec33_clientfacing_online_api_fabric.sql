-- Investec-33: client-facing flag + BIC registration + online/API + linked view (idempotent)
BEGIN;
UPDATE public."BankAccountPairings" SET "IsClientFacing"=true,"LastModified"=now()
WHERE "Id" IN ('PAIR-BD687FC906662948','PAIR-173BA510C7A4611F','PAIR-895396371539CE62','PAIR-D5B6D03759CE3DD1','PAIR-84A465EEB6534CC8','PAIR-6794FB9853409FD7','PAIR-4C6BAF597089574D','PAIR-2E81C221FE51C05A','PAIR-C28C3C0A4CA6A789','PAIR-6AB860E46BE3CE04','PAIR-2E7735ABD8949D51','PAIR-4E339DA67FFB1E7B','PAIR-3B8F09986132C32F','PAIR-329F382B509099F9','PAIR-06E58743EDC99CB2','PAIR-3B2EDC20D67D736E','PAIR-4E450C6884EE0D87','PAIR-78506E4903125BDE','PAIR-73F1213F0B325F41','PAIR-06BF0FA8643ADEC3','PAIR-362044BF17C68E1E','PAIR-99FE79F5A0475720','PAIR-130483A97FF9E1B8','PAIR-EA9BAE829CCB6D8F','PAIR-119202380CBD5A28','PAIR-BDF20A185336F2AC','PAIR-6B8DCD48331B6DB0','PAIR-D45FFFED12A8D268','PAIR-9FDEF9EF719A4452','PAIR-17696AE8DB943DFB','PAIR-C8594854444ADBC2','PAIR-BF56711C7F5D8D29','PAIR-CCF7F36B42D680C6');
UPDATE public."BankAccountPairings" SET "IsActive"=false,"LastModified"=now()
WHERE "Id"='ID-20260619201233';

DROP TABLE IF EXISTS _t;
CREATE TEMP TABLE _t AS SELECT * FROM public.bic_directory WHERE "SwiftBic"='FIRNZAJJ' LIMIT 1;
UPDATE _t SET "Id"=(SELECT max("Id")+1 FROM public.bic_directory),
  "InstitutionId"='ZA-INVESTEC-001',"InstitutionName"='Investec Bank Limited',"SwiftBic"='IVESZAJJ',
  "Country"='ZA',"Region"='AF',"PrimaryCurrency"='ZAR',"Timezone"='Africa/Johannesburg',
  "Corridors"='["ZAR-INVESTEC-SWIFT","ZAR-INVESTEC-SAMOS","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveCorridorIds"='["ZAR-INVESTEC-SWIFT","ZAR-INVESTEC-SAMOS","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveRails"='["SWIFT","SAMOS","EFT","SASWITCH"]'::jsonb,
  "NormalAccountNumber"='',"PersonalAccountNumber"='',"CardNumber"='',
  "FxSettlementAccount"='FX-ZA-INVESTEC',"FxBaseCurrency"='ZAR',
  "OnlineAccessStatus"='ACTIVE',"ApiAccessEnabled"=true,"MobileAccessEnabled"=true,"OpenBankingEnabled"=true,
  "CreatedAt"=now(),"UpdatedAt"=now();
INSERT INTO public.bic_directory SELECT * FROM _t
  WHERE NOT EXISTS (SELECT 1 FROM public.bic_directory d WHERE d."SwiftBic"='IVESZAJJ');
DROP TABLE _t;

DROP TABLE IF EXISTS _t;
CREATE TEMP TABLE _t AS SELECT * FROM public.bic_directory WHERE "SwiftBic"='FIRNZAJJ' LIMIT 1;
UPDATE _t SET "Id"=(SELECT max("Id")+1 FROM public.bic_directory),
  "InstitutionId"='NL-INVESTEC-001',"InstitutionName"='Investec Bank N.V.',"SwiftBic"='INVENL2X',
  "Country"='NL',"Region"='EU',"PrimaryCurrency"='EUR',"Timezone"='Europe/Amsterdam',
  "Corridors"='["EUR-INVESTEC-SEPA","EUR-INVESTEC-TARGET2","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveCorridorIds"='["EUR-INVESTEC-SEPA","EUR-INVESTEC-TARGET2","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveRails"='["SWIFT","SEPA","TARGET2"]'::jsonb,
  "NormalAccountNumber"='',"PersonalAccountNumber"='',"CardNumber"='',
  "FxSettlementAccount"='FX-NL-INVESTEC',"FxBaseCurrency"='EUR',
  "OnlineAccessStatus"='ACTIVE',"ApiAccessEnabled"=true,"MobileAccessEnabled"=true,"OpenBankingEnabled"=true,
  "CreatedAt"=now(),"UpdatedAt"=now();
INSERT INTO public.bic_directory SELECT * FROM _t
  WHERE NOT EXISTS (SELECT 1 FROM public.bic_directory d WHERE d."SwiftBic"='INVENL2X');
DROP TABLE _t;

DROP TABLE IF EXISTS _t;
CREATE TEMP TABLE _t AS SELECT * FROM public.bic_directory WHERE "SwiftBic"='FIRNZAJJ' LIMIT 1;
UPDATE _t SET "Id"=(SELECT max("Id")+1 FROM public.bic_directory),
  "InstitutionId"='GB-INVESTEC-001',"InstitutionName"='Investec Bank plc',"SwiftBic"='IVESGB2L',
  "Country"='GB',"Region"='EU',"PrimaryCurrency"='GBP',"Timezone"='Europe/London',
  "Corridors"='["GBP-INVESTEC-FPS","GBP-INVESTEC-CHAPS","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveCorridorIds"='["GBP-INVESTEC-FPS","GBP-INVESTEC-CHAPS","USD-INVESTEC-SWIFT"]'::jsonb,"ActiveRails"='["SWIFT","FPS","CHAPS","BACS"]'::jsonb,
  "NormalAccountNumber"='',"PersonalAccountNumber"='',"CardNumber"='',
  "FxSettlementAccount"='FX-GB-INVESTEC',"FxBaseCurrency"='GBP',
  "OnlineAccessStatus"='ACTIVE',"ApiAccessEnabled"=true,"MobileAccessEnabled"=true,"OpenBankingEnabled"=true,
  "CreatedAt"=now(),"UpdatedAt"=now();
INSERT INTO public.bic_directory SELECT * FROM _t
  WHERE NOT EXISTS (SELECT 1 FROM public.bic_directory d WHERE d."SwiftBic"='IVESGB2L');
DROP TABLE _t;
-- consents (required by LinkedBankAccounts FK)
INSERT INTO public."BankConsents"
 ("Id","UserId","ConsentId","Provider","BankName","Scope","Status","ExpiresAt","AdditionalData","CreatedAt","UpdatedAt")
SELECT c.cid::uuid, c.usr, c.cid, 'INVESTEC', c.bank,
       'accounts balances transactions online_banking api_access','ACTIVE',
       now()+interval '5 years',
       jsonb_build_object('source','BAP-INVESTEC-33','account',c.acct,'bic',c.bic),
       now(), now()
FROM (VALUES
('a6d29281-c290-4d1a-8531-4add1fa26a28','kate-maiden','1045938133','Investec Bank N.V.','INVENL2X'),
('7ba2d6ee-6097-40e4-b8e4-1245c4aefda5','luke-maiden','1060598878','Investec Bank N.V.','INVENL2X'),
('32970b63-7eb7-4aea-bece-a5773ec2d42e','erica-swart','1091327456','Investec Bank N.V.','INVENL2X'),
('dc4b2356-6f0a-46e1-bba6-d46930400b73','wyatt-milton','1014032004','Investec Bank Limited','IVESZAJJ'),
('42dfcdc8-42c9-4ddf-97cf-cdcf275d3167','lwandisa-majali','1015752799','Investec Bank Limited','IVESZAJJ'),
('a604753d-cb9d-4a9c-812f-dbaa1a4b49e1','corne-kotze','1020053318','Investec Bank Limited','IVESZAJJ'),
('9533260c-ea6c-4c28-bb0b-200bd3502fa3','jethro-rombwa','1031627156','Investec Bank Limited','IVESZAJJ'),
('7acb7790-44ce-4fdf-938a-1d14a1dad145','philip-smith','1035957385','Investec Bank Limited','IVESZAJJ'),
('903a30fa-548d-4bc6-8bd0-f2aaae01efd0','christiaan-sklar','1048564939','Investec Bank Limited','IVESZAJJ'),
('0e00d669-e033-4e1f-a0e0-3179f9cc8d21','thabiso-mokoena','1049722300','Investec Bank Limited','IVESZAJJ'),
('e4a541b7-a963-4330-93bd-3ba976dcf070','zelmarie-botha','1057831684','Investec Bank Limited','IVESZAJJ'),
('9e92e772-ce77-4faa-8bd2-c057a72d09d5','cornelius-hlatswayo','1065964873','Investec Bank Limited','IVESZAJJ'),
('3898c87c-67a9-4ea5-941b-1b2f5e52b48c','philip-jr','1066897792','Investec Bank Limited','IVESZAJJ'),
('fc9e5a15-888f-4623-bbfb-5b6d1f75761b','jonathan-gumbi','1069276220','Investec Bank Limited','IVESZAJJ'),
('32b2f9e7-cc34-441f-a95d-094190e120d9','corne-tonder','1070215963','Investec Bank Limited','IVESZAJJ'),
('85e29e54-7767-491a-8f38-b72e4f8a5668','dr-coangae','1070309384','Investec Bank Limited','IVESZAJJ'),
('fb187797-2158-4071-bb34-a57da24ae3fc','eugene-joubert','1078405400','Investec Bank Limited','IVESZAJJ'),
('7798816d-a9da-4297-9888-77b0821c235e','stephen-senkubuge','1079922737','Investec Bank Limited','IVESZAJJ'),
('5bc47c91-0efb-456e-8e44-d75a14c22b48','elise-tshilumba','1084898855','Investec Bank Limited','IVESZAJJ'),
('2795e89d-c1fe-4d3a-b173-a2a2b77561cc','alexander-sklar','1090438485','Investec Bank Limited','IVESZAJJ'),
('3dc524d8-2e29-4479-ba6d-3c60f9845d87','philip-snr','1093454567','Investec Bank Limited','IVESZAJJ'),
('66e54c9a-3006-4b88-80d0-5adbca4ff838','promise-ncube','1095776160','Investec Bank Limited','IVESZAJJ'),
('50f4470c-6328-479a-94d1-c41872f5c33c','bryan-maiden','7734246095','Investec Bank Limited','IVESZAJJ'),
('04992061-a216-4326-81ee-19efdc2c6823','bryan-maiden','7744623385','Investec Bank Limited','IVESZAJJ'),
('8eb7a767-6db6-4f76-9e48-d85a2cbcdc3b','bryan-maiden','7778979940','Investec Bank Limited','IVESZAJJ'),
('d5259615-2f6c-469a-912e-13b4f7e6a526','marjorie-bingham','7785850300','Investec Bank Limited','IVESZAJJ'),
('8c059d79-4b3a-4a0a-a48e-df4784c8a9cc','bryan-maiden','7795487888','Investec Bank Limited','IVESZAJJ'),
('6fe3821f-407d-474d-be0f-cd19f0a761a6','bryan-maiden','7799839834','Investec Bank Limited','IVESZAJJ'),
('4a783df2-bcfd-4a09-9bdf-221d0a12c5c2','bryan-maiden','9022788817','Investec Bank Limited','IVESZAJJ'),
('b77c92a6-246c-40f6-b31c-c89dd392df0a','marjorie-bingham','9042479716','Investec Bank Limited','IVESZAJJ'),
('3dbb2528-1150-4afb-a501-4822c7f9df49','francis-heerden','9047683782','Investec Bank Limited','IVESZAJJ'),
('e3d3cb18-8399-4f28-aaa2-28e429827218','david-ford','9077700620','Investec Bank Limited','IVESZAJJ'),
('d54808c2-ec62-4b62-a5f8-c680c7fdf3e7','zaheer-sheikh','1092398196','Investec Bank plc','IVESGB2L')
) AS c(cid,usr,acct,bank,bic)
WHERE NOT EXISTS (SELECT 1 FROM public."BankConsents" bc WHERE bc."Id"=c.cid::uuid);
-- customer-facing linked accounts
INSERT INTO public."LinkedBankAccounts"
 ("Id","ConsentId","ProviderAccountId","Provider","Name","AccountNumber","SortCode","Iban","Currency","AccountType","AvailableBalance","BookedBalance","LastRefreshedAt","SnapshotData","CreatedAt","UpdatedAt")
SELECT gen_random_uuid(), p.cid::uuid, p.acct, 'INVESTEC', p.bank||' '||p.acct,
       p.acct, '', nullif(p.iban,''), p.ccy, 'NOSTRO_CLIENT', 0, 0, now(),
       jsonb_build_object('source','BAP-INVESTEC-33','onlineBanking',true,'apiAccess',true,'pairingId',p.pid),
       now(), now()
FROM (VALUES
('PAIR-BD687FC906662948','a6d29281-c290-4d1a-8531-4add1fa26a28','Investec Bank N.V.','INVENL2X','NL34INVE1045938133','1045938133','EUR'),
('PAIR-173BA510C7A4611F','7ba2d6ee-6097-40e4-b8e4-1245c4aefda5','Investec Bank N.V.','INVENL2X','NL05INVE1060598878','1060598878','EUR'),
('PAIR-895396371539CE62','32970b63-7eb7-4aea-bece-a5773ec2d42e','Investec Bank N.V.','INVENL2X','NL50INVE1091327456','1091327456','EUR'),
('PAIR-D5B6D03759CE3DD1','dc4b2356-6f0a-46e1-bba6-d46930400b73','Investec Bank Limited','IVESZAJJ','','1014032004','ZAR'),
('PAIR-84A465EEB6534CC8','42dfcdc8-42c9-4ddf-97cf-cdcf275d3167','Investec Bank Limited','IVESZAJJ','','1015752799','ZAR'),
('PAIR-6794FB9853409FD7','a604753d-cb9d-4a9c-812f-dbaa1a4b49e1','Investec Bank Limited','IVESZAJJ','','1020053318','ZAR'),
('PAIR-4C6BAF597089574D','9533260c-ea6c-4c28-bb0b-200bd3502fa3','Investec Bank Limited','IVESZAJJ','','1031627156','ZAR'),
('PAIR-2E81C221FE51C05A','7acb7790-44ce-4fdf-938a-1d14a1dad145','Investec Bank Limited','IVESZAJJ','','1035957385','ZAR'),
('PAIR-C28C3C0A4CA6A789','903a30fa-548d-4bc6-8bd0-f2aaae01efd0','Investec Bank Limited','IVESZAJJ','','1048564939','ZAR'),
('PAIR-6AB860E46BE3CE04','0e00d669-e033-4e1f-a0e0-3179f9cc8d21','Investec Bank Limited','IVESZAJJ','','1049722300','ZAR'),
('PAIR-2E7735ABD8949D51','e4a541b7-a963-4330-93bd-3ba976dcf070','Investec Bank Limited','IVESZAJJ','','1057831684','ZAR'),
('PAIR-4E339DA67FFB1E7B','9e92e772-ce77-4faa-8bd2-c057a72d09d5','Investec Bank Limited','IVESZAJJ','','1065964873','ZAR'),
('PAIR-3B8F09986132C32F','3898c87c-67a9-4ea5-941b-1b2f5e52b48c','Investec Bank Limited','IVESZAJJ','','1066897792','ZAR'),
('PAIR-329F382B509099F9','fc9e5a15-888f-4623-bbfb-5b6d1f75761b','Investec Bank Limited','IVESZAJJ','','1069276220','ZAR'),
('PAIR-06E58743EDC99CB2','32b2f9e7-cc34-441f-a95d-094190e120d9','Investec Bank Limited','IVESZAJJ','','1070215963','ZAR'),
('PAIR-3B2EDC20D67D736E','85e29e54-7767-491a-8f38-b72e4f8a5668','Investec Bank Limited','IVESZAJJ','','1070309384','ZAR'),
('PAIR-4E450C6884EE0D87','fb187797-2158-4071-bb34-a57da24ae3fc','Investec Bank Limited','IVESZAJJ','','1078405400','ZAR'),
('PAIR-78506E4903125BDE','7798816d-a9da-4297-9888-77b0821c235e','Investec Bank Limited','IVESZAJJ','','1079922737','ZAR'),
('PAIR-73F1213F0B325F41','5bc47c91-0efb-456e-8e44-d75a14c22b48','Investec Bank Limited','IVESZAJJ','','1084898855','ZAR'),
('PAIR-06BF0FA8643ADEC3','2795e89d-c1fe-4d3a-b173-a2a2b77561cc','Investec Bank Limited','IVESZAJJ','','1090438485','ZAR'),
('PAIR-362044BF17C68E1E','3dc524d8-2e29-4479-ba6d-3c60f9845d87','Investec Bank Limited','IVESZAJJ','','1093454567','ZAR'),
('PAIR-99FE79F5A0475720','66e54c9a-3006-4b88-80d0-5adbca4ff838','Investec Bank Limited','IVESZAJJ','','1095776160','ZAR'),
('PAIR-130483A97FF9E1B8','50f4470c-6328-479a-94d1-c41872f5c33c','Investec Bank Limited','IVESZAJJ','','7734246095','ZAR'),
('PAIR-EA9BAE829CCB6D8F','04992061-a216-4326-81ee-19efdc2c6823','Investec Bank Limited','IVESZAJJ','','7744623385','ZAR'),
('PAIR-119202380CBD5A28','8eb7a767-6db6-4f76-9e48-d85a2cbcdc3b','Investec Bank Limited','IVESZAJJ','','7778979940','ZAR'),
('PAIR-BDF20A185336F2AC','d5259615-2f6c-469a-912e-13b4f7e6a526','Investec Bank Limited','IVESZAJJ','','7785850300','ZAR'),
('PAIR-6B8DCD48331B6DB0','8c059d79-4b3a-4a0a-a48e-df4784c8a9cc','Investec Bank Limited','IVESZAJJ','','7795487888','ZAR'),
('PAIR-D45FFFED12A8D268','6fe3821f-407d-474d-be0f-cd19f0a761a6','Investec Bank Limited','IVESZAJJ','','7799839834','ZAR'),
('PAIR-9FDEF9EF719A4452','4a783df2-bcfd-4a09-9bdf-221d0a12c5c2','Investec Bank Limited','IVESZAJJ','','9022788817','ZAR'),
('PAIR-17696AE8DB943DFB','b77c92a6-246c-40f6-b31c-c89dd392df0a','Investec Bank Limited','IVESZAJJ','','9042479716','ZAR'),
('PAIR-C8594854444ADBC2','3dbb2528-1150-4afb-a501-4822c7f9df49','Investec Bank Limited','IVESZAJJ','','9047683782','ZAR'),
('PAIR-BF56711C7F5D8D29','e3d3cb18-8399-4f28-aaa2-28e429827218','Investec Bank Limited','IVESZAJJ','','9077700620','ZAR'),
('PAIR-CCF7F36B42D680C6','d54808c2-ec62-4b62-a5f8-c680c7fdf3e7','Investec Bank plc','IVESGB2L','GB07IVES1234561092398196','1092398196','GBP')
) AS p(pid,cid,bank,bic,iban,acct,ccy)
WHERE NOT EXISTS (SELECT 1 FROM public."LinkedBankAccounts" l WHERE l."Provider"='INVESTEC' AND l."AccountNumber"=p.acct);
COMMIT;
SELECT 'client_facing', COUNT(*) FROM public."BankAccountPairings" WHERE "IsClientFacing"=true AND "Id" IN ('PAIR-BD687FC906662948','PAIR-173BA510C7A4611F','PAIR-895396371539CE62','PAIR-D5B6D03759CE3DD1','PAIR-84A465EEB6534CC8','PAIR-6794FB9853409FD7','PAIR-4C6BAF597089574D','PAIR-2E81C221FE51C05A','PAIR-C28C3C0A4CA6A789','PAIR-6AB860E46BE3CE04','PAIR-2E7735ABD8949D51','PAIR-4E339DA67FFB1E7B','PAIR-3B8F09986132C32F','PAIR-329F382B509099F9','PAIR-06E58743EDC99CB2','PAIR-3B2EDC20D67D736E','PAIR-4E450C6884EE0D87','PAIR-78506E4903125BDE','PAIR-73F1213F0B325F41','PAIR-06BF0FA8643ADEC3','PAIR-362044BF17C68E1E','PAIR-99FE79F5A0475720','PAIR-130483A97FF9E1B8','PAIR-EA9BAE829CCB6D8F','PAIR-119202380CBD5A28','PAIR-BDF20A185336F2AC','PAIR-6B8DCD48331B6DB0','PAIR-D45FFFED12A8D268','PAIR-9FDEF9EF719A4452','PAIR-17696AE8DB943DFB','PAIR-C8594854444ADBC2','PAIR-BF56711C7F5D8D29','PAIR-CCF7F36B42D680C6');
SELECT 'bic_registered', "SwiftBic","OnlineAccessStatus","ApiAccessEnabled" FROM public.bic_directory WHERE "SwiftBic" IN ('IVESZAJJ','INVENL2X','IVESGB2L');
SELECT 'consents', COUNT(*) FROM public."BankConsents" WHERE "Provider"='INVESTEC';
SELECT 'linked', COUNT(*) FROM public."LinkedBankAccounts" WHERE "Provider"='INVESTEC';
