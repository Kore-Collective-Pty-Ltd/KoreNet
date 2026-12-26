UPDATE fabric.linked_bank_accounts SET id='4108061' WHERE id='LINK-SMBC-4108061-EUR';
UPDATE fabric.linked_bank_accounts SET id='226-5267429' WHERE id='LINK-SMBC-2265267429-EUR';
GO
SELECT id,vault_id,kore_id,account_number,currency FROM fabric.linked_bank_accounts WHERE currency='EUR';
