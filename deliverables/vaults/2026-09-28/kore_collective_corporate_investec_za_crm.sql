BEGIN;
INSERT INTO public.crm_banking_accounts
 ("id","account_number","iban","bank_id","bank_name","account_type","currency","balance","swift_bic","beneficiary_id","purpose","status","created_at","updated_at")
SELECT gen_random_uuid(),'1092140632','',NULL,'Investec Bank Limited','CORPORATE_TREASURY','ZAR',0,'IVESZAJJ',
 (SELECT c."id"::text FROM public.crm_contacts c WHERE c."data"->>'signer_slug'='kore-collective' OR lower(c."name")='kore collective (pty) ltd' LIMIT 1),
 'KORE_COLLECTIVE_TREASURY','ACTIVE',now(),now()
WHERE NOT EXISTS (SELECT 1 FROM public.crm_banking_accounts b WHERE b."account_number"='1092140632' AND b."swift_bic"='IVESZAJJ');
-- attach all three corporate accounts to the Kore Collective profile
UPDATE public.crm_contacts c SET
 "primary_bank_name"='Investec',"primary_currency"='ZAR',"primary_bic"='IVESZAJJ',
 "primary_account"=coalesce(nullif(c."primary_account",''),'1092140632'),
 "country"='ZA',"updated_at"=now(),
 "data"=coalesce(c."data",'{}'::jsonb) || jsonb_build_object(
   'treasury_accounts', jsonb_build_array(
     jsonb_build_object('account','1092140632','bic','IVESZAJJ','ccy','ZAR','region','ZA','type','CORPORATE_TREASURY'),
     jsonb_build_object('account','1070313920','bic','INVENL2X','ccy','EUR','region','NL','type','CORPORATE_TREASURY','iban','NL53INVE1070313920'),
     jsonb_build_object('account','10924564','bic','IVESGB2L','ccy','GBP','region','GB','type','CORPORATE_TREASURY_WEALTH','iban','GB41IVES12345610924564')),
   'capabilities','["ONLINE_BANKING","API_ACCESS","TREASURY_ONLINE","WEALTH_MANAGEMENT"]')
WHERE c."data"->>'signer_slug'='kore-collective' OR lower(c."name")='kore collective (pty) ltd';
COMMIT;
SELECT account_number,swift_bic,currency,account_type,status,beneficiary_id IS NOT NULL AS linked FROM public.crm_banking_accounts
 WHERE beneficiary_id=(SELECT c."id"::text FROM public.crm_contacts c WHERE c."data"->>'signer_slug'='kore-collective' LIMIT 1) OR account_number IN ('1092140632','1070313920','10924564');
