import subprocess, json, pyodbc, struct
tok = json.loads(subprocess.run(['az','account','get-access-token','--resource','https://database.windows.net'], shell=True, capture_output=True, text=True).stdout)['accessToken']
tb = tok.encode('utf-16-le'); packed = struct.pack('<i', len(tb)) + tb
cn = pyodbc.connect('DRIVER={ODBC Driver 17 for SQL Server};SERVER=korenet-sql-san-prod.database.windows.net;DATABASE=KoreNetProd;', attrs_before={1256: packed})
cur = cn.cursor()
cur.execute("""
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON t.schema_id=s.schema_id WHERE s.name='fabric' AND t.name='TransferHolds')
CREATE TABLE [fabric].[TransferHolds] (
    [Id] uniqueidentifier NOT NULL,
    [HoldId] nvarchar(64) NOT NULL,
    [TransferId] nvarchar(128) NOT NULL,
    [CorrelationId] nvarchar(64) NOT NULL,
    [HoldType] nvarchar(64) NOT NULL,
    [State] nvarchar(16) NOT NULL,
    [Reason] nvarchar(1024) NOT NULL,
    [PlacedBy] nvarchar(128) NOT NULL,
    [PlacedAtUtc] datetimeoffset NOT NULL,
    [ApprovedDesignatedAccountId] nvarchar(128) NULL,
    [ApprovedBeneficialHolderId] nvarchar(128) NULL,
    [AuthorizedAmount] decimal(38,18) NULL,
    [AuthorizedCurrency] nvarchar(16) NULL,
    [CauseResolved] bit NOT NULL,
    [ReleaseApprovalId] nvarchar(128) NULL,
    [ApprovalsComplete] bit NOT NULL,
    [ResolvedAtUtc] datetimeoffset NULL,
    [ResolvedBy] nvarchar(128) NULL,
    [ResolutionReason] nvarchar(1024) NULL,
    [LastRevalidatedAtUtc] datetimeoffset NULL,
    [RevalidationCount] int NOT NULL,
    [LastUnmetConditionsJson] nvarchar(2048) NULL,
    [RowVersion] rowversion NULL,
    CONSTRAINT [PK_TransferHolds] PRIMARY KEY ([Id])
);""")
for idx, cols, uniq in [
    ('IX_TransferHolds_HoldId', '([HoldId])', 'UNIQUE'),
    ('IX_TransferHolds_PlacedAtUtc', '([PlacedAtUtc])', ''),
    ('IX_TransferHolds_State', '([State])', ''),
    ('IX_TransferHolds_TransferId', '([TransferId])', ''),
    ('IX_TransferHolds_TransferId_State', '([TransferId], [State])', ''),
]:
    cur.execute(f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name='{idx}') CREATE {uniq} INDEX [{idx}] ON [fabric].[TransferHolds] {cols};")
cur.execute("IF NOT EXISTS (SELECT 1 FROM __EFMigrationsHistory WHERE MigrationId='20261112085320_TransferHolds') INSERT INTO __EFMigrationsHistory (MigrationId, ProductVersion) VALUES ('20261112085320_TransferHolds', '10.0.3');")
cn.commit()
cur.execute('SELECT COUNT(*) FROM fabric.TransferHolds')
print('TransferHolds OK, rows:', cur.fetchone()[0])
