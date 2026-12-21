using System.Collections.Concurrent;
using System.Data.Common;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// Durable store for outbound-instruction journal entries. The in-memory
/// implementation is the default; the SQL implementation is selected when
/// <see cref="Omega777ExecutionControlsOptions.SqlConnectionFactory"/> is set
/// (requires migrations-sql/omega777-execution-controls.sql to be applied).
/// </summary>
public interface IInstructionJournal
{
    Task<InstructionJournalEntry?> FindAsync(string route, string uetr, CancellationToken ct = default);

    Task<InstructionJournalEntry> UpsertAsync(InstructionJournalEntry entry, CancellationToken ct = default);

    /// <summary>Entries whose transmission outcome is unresolved and need recovery attention.</summary>
    Task<IReadOnlyList<InstructionJournalEntry>> ListAmbiguousAsync(CancellationToken ct = default);
}

/// <summary>Process-local journal — used in tests and single-replica deployments.</summary>
public sealed class InMemoryInstructionJournal : IInstructionJournal
{
    private readonly ConcurrentDictionary<string, InstructionJournalEntry> _entries = new(StringComparer.Ordinal);

    private static string Key(string route, string uetr) => $"{route}|{uetr}";

    public Task<InstructionJournalEntry?> FindAsync(string route, string uetr, CancellationToken ct = default) =>
        Task.FromResult(_entries.TryGetValue(Key(route, uetr), out var entry) ? entry : null);

    public Task<InstructionJournalEntry> UpsertAsync(InstructionJournalEntry entry, CancellationToken ct = default)
    {
        entry.UpdatedAt = DateTimeOffset.UtcNow;
        _entries.AddOrUpdate(Key(entry.Route, entry.Uetr), entry, (_, _) => entry);
        return Task.FromResult(entry);
    }

    public Task<IReadOnlyList<InstructionJournalEntry>> ListAmbiguousAsync(CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<InstructionJournalEntry>>(_entries.Values
            .Where(e => e.State is InstructionState.Dispatching or InstructionState.Unknown)
            .ToList());
}

/// <summary>
/// SQL-backed journal on dbo.omega777_instruction_journal. Connection factory
/// comes from <see cref="Omega777ExecutionControlsOptions.SqlConnectionFactory"/>.
/// </summary>
public sealed class SqlInstructionJournal : IInstructionJournal
{
    private readonly Func<DbConnection> _connectionFactory;

    public SqlInstructionJournal(Func<DbConnection> connectionFactory) =>
        _connectionFactory = connectionFactory;

    public async Task<InstructionJournalEntry?> FindAsync(string route, string uetr, CancellationToken ct = default)
    {
        await using var conn = _connectionFactory();
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT instruction_id, route, uetr, correlation_id, amount, currency,
                   beneficiary_account, execution_path, state, bank_reference, last_error,
                   caller_id, attempt_count, created_at, updated_at
            FROM dbo.omega777_instruction_journal
            WHERE route = @route AND uetr = @uetr;
            """;
        AddParam(cmd, "@route", route);
        AddParam(cmd, "@uetr", uetr);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        return await reader.ReadAsync(ct) ? ReadEntry(reader) : null;
    }

    public async Task<InstructionJournalEntry> UpsertAsync(InstructionJournalEntry entry, CancellationToken ct = default)
    {
        entry.UpdatedAt = DateTimeOffset.UtcNow;
        await using var conn = _connectionFactory();
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            MERGE dbo.omega777_instruction_journal AS t
            USING (SELECT @instruction_id AS instruction_id) AS s
                ON t.instruction_id = s.instruction_id
            WHEN MATCHED THEN UPDATE SET
                state = @state, bank_reference = @bank_reference, last_error = @last_error,
                attempt_count = @attempt_count, updated_at = @updated_at
            WHEN NOT MATCHED THEN INSERT (
                instruction_id, route, uetr, correlation_id, amount, currency,
                beneficiary_account, execution_path, state, bank_reference, last_error,
                caller_id, attempt_count, created_at, updated_at)
            VALUES (
                @instruction_id, @route, @uetr, @correlation_id, @amount, @currency,
                @beneficiary_account, @execution_path, @state, @bank_reference, @last_error,
                @caller_id, @attempt_count, @created_at, @updated_at);
            """;
        AddParams(cmd, entry);
        await cmd.ExecuteNonQueryAsync(ct);
        return entry;
    }

    public async Task<IReadOnlyList<InstructionJournalEntry>> ListAmbiguousAsync(CancellationToken ct = default)
    {
        var results = new List<InstructionJournalEntry>();
        await using var conn = _connectionFactory();
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = """
            SELECT instruction_id, route, uetr, correlation_id, amount, currency,
                   beneficiary_account, execution_path, state, bank_reference, last_error,
                   caller_id, attempt_count, created_at, updated_at
            FROM dbo.omega777_instruction_journal
            WHERE state IN ('Dispatching', 'Unknown');
            """;
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        while (await reader.ReadAsync(ct))
        {
            results.Add(ReadEntry(reader));
        }
        return results;
    }

    private static InstructionJournalEntry ReadEntry(DbDataReader reader) => new()
    {
        InstructionId = reader.GetString(0),
        Route = reader.GetString(1),
        Uetr = reader.GetString(2),
        CorrelationId = reader.IsDBNull(3) ? null : reader.GetString(3),
        Amount = reader.IsDBNull(4) ? null : reader.GetDecimal(4),
        Currency = reader.IsDBNull(5) ? null : reader.GetString(5),
        BeneficiaryAccount = reader.IsDBNull(6) ? null : reader.GetString(6),
        Path = (ExecutionPath)reader.GetInt32(7),
        State = Enum.Parse<InstructionState>(reader.GetString(8)),
        BankReference = reader.IsDBNull(9) ? null : reader.GetString(9),
        LastError = reader.IsDBNull(10) ? null : reader.GetString(10),
        CallerId = reader.IsDBNull(11) ? null : reader.GetString(11),
        AttemptCount = reader.GetInt32(12),
        CreatedAt = new DateTimeOffset(DateTime.SpecifyKind(reader.GetDateTime(13), DateTimeKind.Utc)),
        UpdatedAt = new DateTimeOffset(DateTime.SpecifyKind(reader.GetDateTime(14), DateTimeKind.Utc)),
    };

    private static void AddParams(DbCommand cmd, InstructionJournalEntry e)
    {
        AddParam(cmd, "@instruction_id", e.InstructionId);
        AddParam(cmd, "@route", e.Route);
        AddParam(cmd, "@uetr", e.Uetr);
        AddParam(cmd, "@correlation_id", (object?)e.CorrelationId ?? DBNull.Value);
        AddParam(cmd, "@amount", (object?)e.Amount ?? DBNull.Value);
        AddParam(cmd, "@currency", (object?)e.Currency ?? DBNull.Value);
        AddParam(cmd, "@beneficiary_account", (object?)e.BeneficiaryAccount ?? DBNull.Value);
        AddParam(cmd, "@execution_path", (int)e.Path);
        AddParam(cmd, "@state", e.State.ToString());
        AddParam(cmd, "@bank_reference", (object?)e.BankReference ?? DBNull.Value);
        AddParam(cmd, "@last_error", (object?)e.LastError ?? DBNull.Value);
        AddParam(cmd, "@caller_id", (object?)e.CallerId ?? DBNull.Value);
        AddParam(cmd, "@attempt_count", e.AttemptCount);
        AddParam(cmd, "@created_at", e.CreatedAt);
        AddParam(cmd, "@updated_at", e.UpdatedAt);
    }

    private static void AddParam(DbCommand cmd, string name, object? value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value ?? DBNull.Value;
        cmd.Parameters.Add(p);
    }
}
