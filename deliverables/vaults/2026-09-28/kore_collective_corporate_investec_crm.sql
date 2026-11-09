BEGIN;
INSERT INTO public.crm_contacts
 ("id","name","contact_type","status","country","kyc_status","created_at","updated_at","data")
SELECT gen_random_uuid(),'Kore Collective (Pty) Ltd','INSTITUTION','ACTIVE','ZA','NOT_STARTED',now(),now(),
 jsonb_build_object('signer_slug','kore-collective','source','KORE-CORP-TREASURY','registration','2020/118214/07')
WHERE NOT EXISTS (SELECT 1 FROM public.crm_contacts c WHERE c."data"->>'signer_slug'='kore-collective' OR lower(c."name")='kore collective (pty) ltd');
INSERT INTO public.crm_banking_accounts
 ("id","account_number","iban","bank_id","bank_name","account_type","currency","balance","swift_bic","beneficiary_id","purpose","status","created_at","updated_at")
SELECT gen_random_uuid(),'1070313920','NL53INVE1070313920',NULL,'Investec Bank N.V.','CORPORATE_TREASURY','EUR',0,'INVENL2X',
 (SELECT c."id"::text FROM public.crm_contacts c WHERE c."data"->>'signer_slug'='kore-collective' OR lower(c."name")='kore collective (pty) ltd' LIMIT 1),
 'KORE_COLLECTIVE_TREASURY','ACTIVE',now(),now()
WHERE NOT EXISTS (SELECT 1 FROM public.crm_banking_accounts b WHERE b."account_number"='1070313920' AND b."swift_bic"='INVENL2X');
INSERT INTO public.crm_banking_accounts
 ("id","account_number","iban","bank_id","bank_name","account_type","currency","balance","swift_bic","beneficiary_id","purpose","status","created_at","updated_at")
SELECT gen_random_uuid(),'10924564','GB41IVES12345610924564',NULL,'Investec Bank plc','CORPORATE_TREASURY_WEALTH','GBP',0,'IVESGB2L',
 (SELECT c."id"::text FROM public.crm_contacts c WHERE c."data"->>'signer_slug'='kore-collective' OR lower(c."name")='kore collective (pty) ltd' LIMIT 1),
 'KORE_COLLECTIVE_TREASURY_WEALTH','ACTIVE',now(),now()
WHERE NOT EXISTS (SELECT 1 FROM public.crm_banking_accounts b WHERE b."account_number"='10924564' AND b."swift_bic"='IVESGB2L');
COMMIT;
SELECT account_number,iban,swift_bic,account_type,status FROM public.crm_banking_accounts WHERE account_number IN ('1070313920','10924564');
