
ALTER TABLE VaultRecords ADD COLUMN KoreId NVARCHAR(34) NULL;
ALTER TABLE BankAccountPairings ADD COLUMN KoreId NVARCHAR(34) NULL;
ALTER TABLE BankAccountPairings ADD COLUMN VaultKoreId NVARCHAR(34) NULL;
ALTER TABLE IdentityRecords ADD COLUMN KoreId NVARCHAR(34) NULL;

CREATE INDEX IX_VaultRecords_KoreId ON VaultRecords(KoreId);
CREATE INDEX IX_BankAccountPairings_KoreId ON BankAccountPairings(KoreId);
CREATE INDEX IX_BankAccountPairings_VaultKoreId ON BankAccountPairings(VaultKoreId);
CREATE INDEX IX_IdentityRecords_KoreId ON IdentityRecords(KoreId);
