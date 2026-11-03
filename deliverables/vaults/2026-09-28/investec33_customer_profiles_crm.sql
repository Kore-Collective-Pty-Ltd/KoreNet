-- Investec-33 customer profiles + client-facing banking accounts (idempotent)
BEGIN;
CREATE TEMP TABLE _pair(pair_id text,vault_id text,bank text,bic text,iban text,acct text,signers text,juris text,ccy text,ctry text);
INSERT INTO _pair VALUES
('PAIR-BD687FC906662948','KORE-VLT-020B7AC5-0BDC','Investec Bank N.V.','INVENL2X','NL34INVE1045938133','1045938133','kate-maiden','NETHERLANDS','EUR','NL'),
('PAIR-173BA510C7A4611F','KORE-VLT-04C0D827-262F','Investec Bank N.V.','INVENL2X','NL05INVE1060598878','1060598878','luke-maiden','NETHERLANDS','EUR','NL'),
('PAIR-895396371539CE62','KORE-VLT-01C546AB-1180','Investec Bank N.V.','INVENL2X','NL50INVE1091327456','1091327456','erica-swart','NETHERLANDS','EUR','NL'),
('PAIR-D5B6D03759CE3DD1','KORE-VLT-05AA7B38-0482','Investec Bank Limited','IVESZAJJ','','1014032004','wyatt-milton','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-84A465EEB6534CC8','KORE-VLT-0153BCA7-10DD','Investec Bank Limited','IVESZAJJ','','1015752799','lwandisa-majali','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-6794FB9853409FD7','KORE-VLT-058E1E0E-0F74','Investec Bank Limited','IVESZAJJ','','1020053318','corne-kotze','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-4C6BAF597089574D','KORE-VLT-04EF568D-1FEB','Investec Bank Limited','IVESZAJJ','','1031627156','jethro-rombwa','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-2E81C221FE51C05A','KORE-VLT-03B0768F-1D05','Investec Bank Limited','IVESZAJJ','','1035957385','philip-smith','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-C28C3C0A4CA6A789','KORE-VLT-01DB54E4-1B9A','Investec Bank Limited','IVESZAJJ','','1048564939','christiaan-sklar','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-6AB860E46BE3CE04','KORE-VLT-03EEB033-1B4F','Investec Bank Limited','IVESZAJJ','','1049722300','thabiso-mokoena','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-2E7735ABD8949D51','KORE-VLT-02D87C85-1037','Investec Bank Limited','IVESZAJJ','','1057831684','zelmarie-botha','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-4E339DA67FFB1E7B','KORE-VLT-05492725-1824','Investec Bank Limited','IVESZAJJ','','1065964873','cornelius-hlatswayo','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-3B8F09986132C32F','KORE-VLT-0598267C-0713','Investec Bank Limited','IVESZAJJ','','1066897792','philip-jr','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-329F382B509099F9','KORE-VLT-02F076F9-09AB','Investec Bank Limited','IVESZAJJ','','1069276220','jonathan-gumbi','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-06E58743EDC99CB2','KORE-VLT-03CE98EE-22F3','Investec Bank Limited','IVESZAJJ','','1070215963','corne-tonder','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-3B2EDC20D67D736E','KORE-VLT-050C916A-1E62','Investec Bank Limited','IVESZAJJ','','1070309384','dr-coangae','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-4E450C6884EE0D87','KORE-VLT-03A9D087-2042','Investec Bank Limited','IVESZAJJ','','1078405400','eugene-joubert','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-78506E4903125BDE','KORE-VLT-009BC75A-209F','Investec Bank Limited','IVESZAJJ','','1079922737','stephen-senkubuge','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-73F1213F0B325F41','KORE-VLT-05AD3641-04FE','Investec Bank Limited','IVESZAJJ','','1084898855','elise-tshilumba','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-06BF0FA8643ADEC3','KORE-VLT-02C80527-104C','Investec Bank Limited','IVESZAJJ','','1090438485','alexander-sklar','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-362044BF17C68E1E','KORE-VLT-04D18C46-0578','Investec Bank Limited','IVESZAJJ','','1093454567','philip-snr','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-99FE79F5A0475720','KORE-VLT-043A20B1-07BB','Investec Bank Limited','IVESZAJJ','','1095776160','promise-ncube','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-130483A97FF9E1B8','KORE-VLT-04EF86BA-141D','Investec Bank Limited','IVESZAJJ','','7734246095','bryan-maiden,david-ford,francis-van-heerden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-EA9BAE829CCB6D8F','KORE-VLT-00FAB163-15E1','Investec Bank Limited','IVESZAJJ','','7744623385','bryan-maiden,david-ford,francis-van-heerden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-119202380CBD5A28','KORE-VLT-0579F583-064D','Investec Bank Limited','IVESZAJJ','','7778979940','bryan-maiden,david-ford,francis-van-heerden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-BDF20A185336F2AC','KORE-VLT-042C6193-20F2','Investec Bank Limited','IVESZAJJ','','7785850300','marjorie-bingham','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-6B8DCD48331B6DB0','KORE-VLT-0500F3DD-0D61','Investec Bank Limited','IVESZAJJ','','7795487888','bryan-maiden,david-ford','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-D45FFFED12A8D268','KORE-VLT-04EBF19E-1DCC','Investec Bank Limited','IVESZAJJ','','7799839834','bryan-maiden,david-ford,francis-van-heerden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-9FDEF9EF719A4452','KORE-VLT-014A80F7-0E87','Investec Bank Limited','IVESZAJJ','','9022788817','bryan-maiden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-17696AE8DB943DFB','KORE-VLT-04D72749-1288','Investec Bank Limited','IVESZAJJ','','9042479716','marjorie-bingham','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-C8594854444ADBC2','KORE-VLT-0139DC2F-07D5','Investec Bank Limited','IVESZAJJ','','9047683782','francis-heerden','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-BF56711C7F5D8D29','KORE-VLT-0210CA95-1079','Investec Bank Limited','IVESZAJJ','','9077700620','david-ford','SOUTH_AFRICA','ZAR','ZA'),
('PAIR-CCF7F36B42D680C6','KORE-VLT-05B29A95-1537','Investec Bank plc','IVESGB2L','GB07IVES1234561092398196','1092398196','zaheer-sheikh','UNITED_KINGDOM','GBP','GB');
CREATE TEMP TABLE _signers(slug text,full_name text,canonical text);
INSERT INTO _signers VALUES
('alexander-sklar','Alexander Sklar','alexander-sklar'),
('bryan-maiden','Bryan Maiden','bryan-maiden'),
('christiaan-sklar','Christiaan Sklar','christiaan-sklar'),
('corne-kotze','Corne Kotze','corne-kotze'),
('corne-tonder','Corne Tonder','corne-tonder'),
('cornelius-hlatswayo','Cornelius Hlatswayo','cornelius-hlatswayo'),
('david-ford','David Ford','david-ford'),
('dr-coangae','Dr Coangae','dr-coangae'),
('elise-tshilumba','Elise Tshilumba','elise-tshilumba'),
('erica-swart','Erica Swart','erica-swart'),
('eugene-joubert','Eugene Joubert','eugene-joubert'),
('francis-heerden','Francis van Heerden','francis-van-heerden'),
('francis-van-heerden','Francis van Heerden','francis-van-heerden'),
('jethro-rombwa','Jethro Rombwa','jethro-rombwa'),
('jonathan-gumbi','Jonathan Gumbi','jonathan-gumbi'),
('kate-maiden','Kate Maiden','kate-maiden'),
('luke-maiden','Luke Maiden','luke-maiden'),
('lwandisa-majali','Lwandisa Majali','lwandisa-majali'),
('marjorie-bingham','Marjorie Bingham','marjorie-bingham'),
('philip-jr','Philip Jr','philip-jr'),
('philip-smith','Philip Smith','philip-smith'),
('philip-snr','Philip Snr','philip-snr'),
('promise-ncube','Promise Ncube','promise-ncube'),
('stephen-senkubuge','Stephen Senkubuge','stephen-senkubuge'),
('thabiso-mokoena','Thabiso Mokoena','thabiso-mokoena'),
('wyatt-milton','Wyatt Milton','wyatt-milton'),
('zaheer-sheikh','Zaheer Sheikh','zaheer-sheikh'),
('zelmarie-botha','Zelmarie Botha','zelmarie-botha');
CREATE TEMP TABLE _sp(canonical text,pair_id text,acct text,iban text,bic text,bank text,juris text,ccy text,ctry text);
INSERT INTO _sp VALUES
('alexander-sklar','PAIR-06BF0FA8643ADEC3','1090438485','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('bryan-maiden','PAIR-9FDEF9EF719A4452','9022788817','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('christiaan-sklar','PAIR-C28C3C0A4CA6A789','1048564939','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('corne-kotze','PAIR-6794FB9853409FD7','1020053318','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('corne-tonder','PAIR-06E58743EDC99CB2','1070215963','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('cornelius-hlatswayo','PAIR-4E339DA67FFB1E7B','1065964873','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('david-ford','PAIR-BF56711C7F5D8D29','9077700620','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('dr-coangae','PAIR-3B2EDC20D67D736E','1070309384','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('elise-tshilumba','PAIR-73F1213F0B325F41','1084898855','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('erica-swart','PAIR-895396371539CE62','1091327456','NL50INVE1091327456','INVENL2X','Investec Bank N.V.','NETHERLANDS','EUR','NL'),
('eugene-joubert','PAIR-4E450C6884EE0D87','1078405400','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('francis-van-heerden','PAIR-C8594854444ADBC2','9047683782','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('jethro-rombwa','PAIR-4C6BAF597089574D','1031627156','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('jonathan-gumbi','PAIR-329F382B509099F9','1069276220','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('kate-maiden','PAIR-BD687FC906662948','1045938133','NL34INVE1045938133','INVENL2X','Investec Bank N.V.','NETHERLANDS','EUR','NL'),
('luke-maiden','PAIR-173BA510C7A4611F','1060598878','NL05INVE1060598878','INVENL2X','Investec Bank N.V.','NETHERLANDS','EUR','NL'),
('lwandisa-majali','PAIR-84A465EEB6534CC8','1015752799','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('marjorie-bingham','PAIR-BDF20A185336F2AC','7785850300','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('philip-jr','PAIR-3B8F09986132C32F','1066897792','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('philip-smith','PAIR-2E81C221FE51C05A','1035957385','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('philip-snr','PAIR-362044BF17C68E1E','1093454567','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('promise-ncube','PAIR-99FE79F5A0475720','1095776160','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('stephen-senkubuge','PAIR-78506E4903125BDE','1079922737','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('thabiso-mokoena','PAIR-6AB860E46BE3CE04','1049722300','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('wyatt-milton','PAIR-D5B6D03759CE3DD1','1014032004','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA'),
('zaheer-sheikh','PAIR-CCF7F36B42D680C6','1092398196','GB07IVES1234561092398196','IVESGB2L','Investec Bank plc','UNITED_KINGDOM','GBP','GB'),
('zelmarie-botha','PAIR-2E7735ABD8949D51','1057831684','','IVESZAJJ','Investec Bank Limited','SOUTH_AFRICA','ZAR','ZA');
-- 1) update existing contacts that match a signer (tag + fill primary_*)
UPDATE public.crm_contacts c SET
  "data" = coalesce(c."data",'{}'::jsonb) || jsonb_build_object('signer_slug',s.canonical,'source','BAP-INVESTEC-33'),
  "primary_account" = coalesce(nullif(c."primary_account",''), sp.acct),
  "primary_bic" = coalesce(nullif(c."primary_bic",''), sp.bic),
  "primary_bank_name" = coalesce(nullif(c."primary_bank_name",''), sp.bank),
  "primary_currency" = coalesce(nullif(c."primary_currency",''), sp.ccy),
  "country" = coalesce(nullif(c."country",''), sp.ctry),
  "updated_at" = now()
FROM _signers s JOIN _sp sp ON sp.canonical=s.canonical
WHERE s.slug=s.canonical
  AND lower(c."name") LIKE '%'||lower(split_part(s.full_name,' ',1))||'%'||lower(regexp_replace(s.full_name,'^.* ',''))||'%'
  AND c."data"->>'signer_slug' IS DISTINCT FROM s.canonical;
-- also update contacts already tagged
UPDATE public.crm_contacts c SET
  "primary_account" = coalesce(nullif(c."primary_account",''), sp.acct),
  "primary_bic" = coalesce(nullif(c."primary_bic",''), sp.bic),
  "primary_bank_name" = coalesce(nullif(c."primary_bank_name",''), sp.bank),
  "primary_currency" = coalesce(nullif(c."primary_currency",''), sp.ccy),
  "country" = coalesce(nullif(c."country",''), sp.ctry),
  "updated_at" = now()
FROM _sp sp
WHERE c."data"->>'signer_slug' = sp.canonical;
-- 2) create missing signer contacts
INSERT INTO public.crm_contacts
  ("id","name","contact_type","status","country","kyc_status","primary_account","primary_bic","primary_bank_name","primary_currency","created_at","updated_at","data")
SELECT gen_random_uuid(), s.full_name,'INDIVIDUAL','ACTIVE',sp.ctry,'NOT_STARTED',
       sp.acct, sp.bic, sp.bank, sp.ccy, now(), now(),
       jsonb_build_object('signer_slug',s.canonical,
         'signer_aliases',(SELECT jsonb_agg(s2.slug) FROM _signers s2 WHERE s2.canonical=s.canonical),
         'source','BAP-INVESTEC-33')
FROM _signers s JOIN _sp sp ON sp.canonical=s.canonical
WHERE s.slug=s.canonical
  AND NOT EXISTS (SELECT 1 FROM public.crm_contacts c
    WHERE c."data"->>'signer_slug'=s.canonical
       OR lower(c."name") LIKE '%'||lower(split_part(s.full_name,' ',1))||'%'||lower(regexp_replace(s.full_name,'^.* ',''))||'%');
-- 3) client-facing banking accounts for the 33 pairings
INSERT INTO public.crm_banking_accounts
  ("id","account_number","iban","bank_id","bank_name","account_type","currency","balance","swift_bic","beneficiary_id","purpose","status","created_at","updated_at")
SELECT gen_random_uuid(), p.acct, nullif(p.iban,''), NULL, p.bank,'NOSTRO_CLIENT',p.ccy,0,p.bic,
  (SELECT c."id"::text FROM public.crm_contacts c
    WHERE c."data"->>'signer_slug' IN (SELECT canonical FROM _signers WHERE slug = split_part(p.signers,',',1))
    LIMIT 1),
  'INVESTEC_CLIENT_ACCOUNT','ACTIVE',now(),now()
FROM _pair p
WHERE NOT EXISTS (SELECT 1 FROM public.crm_banking_accounts b WHERE b."account_number"=p.acct AND b."swift_bic"=p.bic);
COMMIT;
-- verification
SELECT 'contacts_tagged', COUNT(*) FROM public.crm_contacts WHERE "data"->>'signer_slug' IS NOT NULL;
SELECT 'banking_accounts', COUNT(*) FROM public.crm_banking_accounts WHERE "purpose"='INVESTEC_CLIENT_ACCOUNT';
