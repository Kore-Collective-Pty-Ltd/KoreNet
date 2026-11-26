using System.Collections.Concurrent;
using System.Data.Common;
using KoreLedger.Core.Models;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreLedger.Core.Services;

/// <summary>Ledger parity, credit line, and exposure management — backed by SQL Server (or in-memory for tests).</summary>
public sealed class LedgerService : IDisposable
{
    private readonly DbDataSource? _dataSource;
    private readonly ILogger<LedgerService> _logger;
    private readonly bool _inMemory;
    private readonly ConcurrentBag<LedgerEntry> _entries = new();
    private readonly ConcurrentDictionary<string, decimal> _creditLimits = new();
    private bool _disposed;

    /// <summary>Production constructor — backed by SQL Server.</summary>
    public LedgerService(DbDataSource dataSource, ILogger<LedgerService> logger)
    {
        _dataSource = dataSource ?? throw new ArgumentNullException(nameof(dataSource));
        _logger = logger;
        _inMemory = false;
    }

    /// <summary>In-memory constructor for unit/integration tests — no database required.</summary>
    public LedgerService(ILogger<LedgerService> logger)
    {
        _logger = logger;
        _inMemory = true;
    }

    public static async Task EnsureSchemaAsync(DbDataSource dataSource)
    {
        await using var conn = await dataSource.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            IF OBJECT_ID(N'dbo.ledger_entries', 'U') IS NULL
            CREATE TABLE dbo.ledger_entries (
                entry_id       nvarchar(64)   NOT NULL CONSTRAINT PK_ledger_entries PRIMARY KEY,
                account_id     nvarchar(128)  NOT NULL,
                transaction_id nvarchar(128)  NOT NULL,
                entry_type     nvarchar(64)   NOT NULL,
                amount         decimal(38,10) NOT NULL,
                currency       nvarchar(8)    NOT NULL,
                status         nvarchar(32)   NOT NULL CONSTRAINT DF_ledger_entries_status DEFAULT 'Posted',
                posted_at      datetimeoffset NOT NULL CONSTRAINT DF_ledger_entries_posted_at DEFAULT SYSDATETIMEOFFSET(),
                narrative      nvarchar(max)  NULL,
                correlation_id nvarchar(64)   NULL
            );
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_ledger_account' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
            CREATE INDEX ix_ledger_account ON dbo.ledger_entries(account_id);
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_ledger_transaction' AND object_id = OBJECT_ID(N'dbo.ledger_entries'))
            CREATE INDEX ix_ledger_transaction ON dbo.ledger_entries(transaction_id);
            IF OBJECT_ID(N'dbo.credit_limits', 'U') IS NULL
            CREATE TABLE dbo.credit_limits (
                institution_id nvarchar(128)  NOT NULL CONSTRAINT PK_credit_limits PRIMARY KEY,
                credit_limit   decimal(38,10) NOT NULL CONSTRAINT DF_credit_limits_limit DEFAULT 0,
                updated_at     datetimeoffset NOT NULL CONSTRAINT DF_credit_limits_updated DEFAULT SYSDATETIMEOFFSET()
            );
            """;
        await cmd.ExecuteNonQueryAsync();
    }

    public LedgerEntry PostEntry(string accountId, string transactionId, string entryType, decimal amount, string currency, string? narrative = null)
        => PostEntryAsync(accountId, transactionId, entryType, amount, currency, narrative).GetAwaiter().GetResult();

    public async Task<LedgerEntry> PostEntryAsync(string accountId, string transactionId, string entryType, decimal amount, string currency, string? narrative = null)
    {
        var entry = new LedgerEntry
        {
            EntryId        = Guid.NewGuid().ToString("N"),
            AccountId      = accountId,
            TransactionId  = transactionId,
            EntryType      = entryType,
            Amount         = amount,
            Currency       = currency,
            Status         = "Posted",
            Narrative      = narrative
        };

        if (_inMemory)
        {
            _entries.Add(entry);
            _logger.LogInformation("Posted {EntryType} entry {EntryId} for account {AccountId}: {Amount} {Currency}",
                entryType, entry.EntryId, accountId, amount, currency);
            return entry;
        }

        await using var conn = await _dataSource!.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            INSERT INTO dbo.ledger_entries (entry_id, account_id, transaction_id, entry_type, amount, currency, status, posted_at, narrative)
            VALUES (@entryId, @accountId, @transactionId, @entryType, @amount, @currency, @status, @postedAt, @narrative)
            """;
        cmd.AddParam("entryId",        entry.EntryId);
        cmd.AddParam("accountId",      entry.AccountId);
        cmd.AddParam("transactionId",  entry.TransactionId);
        cmd.AddParam("entryType",      entry.EntryType);
        cmd.AddParam("amount",         entry.Amount);
        cmd.AddParam("currency",       entry.Currency);
        cmd.AddParam("status",         entry.Status);
        cmd.AddParam("postedAt",       entry.PostedAt);
        cmd.AddParam("narrative",      entry.Narrative);
        await cmd.ExecuteNonQueryAsync();

        _logger.LogInformation("Posted {EntryType} entry {EntryId} for account {AccountId}: {Amount} {Currency}",
            entryType, entry.EntryId, accountId, amount, currency);
        return entry;
    }

    public decimal GetAccountBalance(string accountId)
        => GetAccountBalanceAsync(accountId).GetAwaiter().GetResult();

    public async Task<decimal> GetAccountBalanceAsync(string accountId)
    {
        if (_inMemory)
            return _entries.Where(e => e.AccountId == accountId && e.Status == "Posted").Sum(e => e.Amount);

        await using var conn = await _dataSource!.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = "SELECT COALESCE(SUM(amount), 0) FROM dbo.ledger_entries WHERE account_id = @accountId AND status = 'Posted'";
        cmd.AddParam("accountId", accountId);
        var result = await cmd.ExecuteScalarAsync();
        return Convert.ToDecimal(result);
    }

    public CreditLineResult CheckCreditLine(string institutionId)
        => CheckCreditLineAsync(institutionId).GetAwaiter().GetResult();

    public async Task<CreditLineResult> CheckCreditLineAsync(string institutionId)
    {
        decimal limit;
        if (_inMemory)
        {
            limit = _creditLimits.TryGetValue(institutionId, out var l) ? l : 0m;
        }
        else
        {
            limit = 0;
            await using var conn = await _dataSource!.OpenConnectionAsync();
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = "SELECT credit_limit FROM dbo.credit_limits WHERE institution_id = @id";
            cmd.AddParam("id", institutionId);
            var result = await cmd.ExecuteScalarAsync();
            if (result != null && result != DBNull.Value)
                limit = Convert.ToDecimal(result);
        }

        var utilization = await GetAccountBalanceAsync($"CL-{institutionId}");
        return new CreditLineResult
        {
            InstitutionId      = institutionId,
            CreditLimit        = limit,
            CurrentUtilization = Math.Abs(utilization),
            Status             = limit == 0 ? "NotConfigured" : Math.Abs(utilization) >= limit ? "Exhausted" : "Available"
        };
    }

    public void SetCreditLimit(string institutionId, decimal limit)
        => SetCreditLimitAsync(institutionId, limit).GetAwaiter().GetResult();

    public async Task SetCreditLimitAsync(string institutionId, decimal limit)
    {
        if (_inMemory)
        {
            _creditLimits[institutionId] = limit;
            _logger.LogInformation("Credit limit for {Institution} set to {Limit}", institutionId, limit);
            return;
        }

        await using var conn = await _dataSource!.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            UPDATE dbo.credit_limits
            SET credit_limit = @limit, updated_at = SYSDATETIMEOFFSET()
            WHERE institution_id = @id;
            IF @@ROWCOUNT = 0
                INSERT INTO dbo.credit_limits (institution_id, credit_limit, updated_at)
                VALUES (@id, @limit, SYSDATETIMEOFFSET());
            """;
        cmd.AddParam("id",    institutionId);
        cmd.AddParam("limit", limit);
        await cmd.ExecuteNonQueryAsync();
        _logger.LogInformation("Credit limit for {Institution} set to {Limit}", institutionId, limit);
    }

    public ExposureResult CalculateExposure(string institutionId, string counterpartyId, decimal collateralHeld)
        => CalculateExposureAsync(institutionId, counterpartyId, collateralHeld).GetAwaiter().GetResult();

    public async Task<ExposureResult> CalculateExposureAsync(string institutionId, string counterpartyId, decimal collateralHeld)
    {
        var grossExposure = Math.Abs(await GetAccountBalanceAsync($"EXP-{institutionId}-{counterpartyId}"));
        var netExposure   = Math.Max(0, grossExposure - collateralHeld);
        return new ExposureResult
        {
            InstitutionId  = institutionId,
            CounterpartyId = counterpartyId,
            GrossExposure  = grossExposure,
            NetExposure    = netExposure,
            CollateralHeld = collateralHeld,
            RiskRating     = netExposure > 10_000_000 ? "High" : netExposure > 1_000_000 ? "Medium" : "Low"
        };
    }

    public IReadOnlyList<LedgerEntry> GetAccountEntries(string accountId)
        => GetAccountEntriesAsync(accountId).GetAwaiter().GetResult();

    public async Task<IReadOnlyList<LedgerEntry>> GetAccountEntriesAsync(string accountId)
    {
        if (_inMemory)
            return _entries.Where(e => e.AccountId == accountId).OrderBy(e => e.PostedAt).ToList();

        var entries = new List<LedgerEntry>();
        await using var conn = await _dataSource!.OpenConnectionAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT entry_id, account_id, transaction_id, entry_type, amount, currency, status, posted_at, narrative, correlation_id
            FROM dbo.ledger_entries WHERE account_id = @accountId ORDER BY posted_at
            """;
        cmd.AddParam("accountId", accountId);
        await using var reader = await cmd.ExecuteReaderAsync();
        while (await reader.ReadAsync())
        {
            entries.Add(new LedgerEntry
            {
                EntryId       = reader.GetString(0),
                AccountId     = reader.GetString(1),
                TransactionId = reader.GetString(2),
                EntryType     = reader.GetString(3),
                Amount        = reader.GetDecimal(4),
                Currency      = reader.GetString(5),
                Status        = reader.GetString(6),
                PostedAt      = reader.GetFieldValue<DateTimeOffset>(7),
                Narrative     = reader.IsDBNull(8) ? null : reader.GetString(8),
                CorrelationId = reader.IsDBNull(9) ? null : reader.GetString(9)
            });
        }
        return entries;
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        // DbDataSource lifetime is managed by DI container
    }
}
