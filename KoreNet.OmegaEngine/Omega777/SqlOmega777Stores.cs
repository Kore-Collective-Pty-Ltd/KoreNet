using System.Data;
using System.Data.Common;
using System.Text.Json;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// MSSQL-backed <see cref="IInstructionJournal"/> — schema omega777
/// (migrations-sql/omega777-execution-controls.sql). The host supplies an
/// authenticated connection factory; this class owns no credentials.
/// Transitions are compare-and-swap on <c>version</c>, so concurrent
/// executors (or a restarted one) can never both move the same instruction.
/// </summary>
public sealed class SqlInstructionJournal(Func<DbConnection> connectionFactory) : IInstructionJournal
{
    private const string Schema = "omega777";
    private static readonly JsonSerializerOptions Json = new();

    public async Task<InstructionJournalEntry> BeginAsync(OutboundInstruction instruction, DateTimeOffset nowUtc, CancellationToken ct = default)
    {
        var fresh = new InstructionJournalEntry(instruction, InstructionState.Prepared, 1, 0, null, null, null,
            [], "instruction identity persisted", nowUtc, nowUtc);
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SET XACT_ABORT ON;
            BEGIN TRAN;
            IF NOT EXISTS (SELECT 1 FROM {Schema}.instructions WITH (UPDLOCK, HOLDLOCK) WHERE instruction_id = @id)
                INSERT INTO {Schema}.instructions
                    (instruction_id, state, version, bank_reference, ull_record_id, entry_json, created_at, updated_at)
                VALUES (@id, @state, 1, NULL, NULL, @json, @now, @now);
            SELECT entry_json FROM {Schema}.instructions WHERE instruction_id = @id;
            COMMIT;
            """;
        Bind(cmd, "@id", instruction.InstructionId);
        Bind(cmd, "@state", fresh.State.ToString());
        Bind(cmd, "@json", JsonSerializer.Serialize(fresh, Json));
        Bind(cmd, "@now", nowUtc);
        var json = (string)(await cmd.ExecuteScalarAsync(ct))!;
        return JsonSerializer.Deserialize<InstructionJournalEntry>(json, Json)!;
    }

    public async Task<InstructionJournalEntry?> GetAsync(string instructionId, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT entry_json FROM {Schema}.instructions WHERE instruction_id = @id;";
        Bind(cmd, "@id", instructionId);
        return await cmd.ExecuteScalarAsync(ct) is string json
            ? JsonSerializer.Deserialize<InstructionJournalEntry>(json, Json)
            : null;
    }

    public async Task<bool> TryReplaceAsync(InstructionJournalEntry expected, InstructionJournalEntry next, CancellationToken ct = default)
    {
        if (next.Version != expected.Version + 1 || next.InstructionId != expected.InstructionId)
            return false;
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            UPDATE {Schema}.instructions
               SET state = @state, version = @nv, bank_reference = @bank, ull_record_id = @ull,
                   entry_json = @json, updated_at = @now
             WHERE instruction_id = @id AND version = @ev;
            """;
        Bind(cmd, "@state", next.State.ToString());
        Bind(cmd, "@nv", next.Version);
        Bind(cmd, "@bank", (object?)next.BankReference ?? DBNull.Value);
        Bind(cmd, "@ull", (object?)next.UllRecordId ?? DBNull.Value);
        Bind(cmd, "@json", JsonSerializer.Serialize(next, Json));
        Bind(cmd, "@now", next.UpdatedAtUtc);
        Bind(cmd, "@id", expected.InstructionId);
        Bind(cmd, "@ev", expected.Version);
        return await cmd.ExecuteNonQueryAsync(ct) == 1;
    }

    public async Task<IReadOnlyList<InstructionJournalEntry>> ListByStateAsync(InstructionState state, CancellationToken ct = default)
    {
        var items = new List<InstructionJournalEntry>();
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT entry_json FROM {Schema}.instructions WHERE state = @state ORDER BY created_at, instruction_id;";
        Bind(cmd, "@state", state.ToString());
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct))
            items.Add(JsonSerializer.Deserialize<InstructionJournalEntry>(r.GetString(0), Json)!);
        return items;
    }

    private async Task<DbConnection> OpenAsync(CancellationToken ct)
    {
        var conn = connectionFactory();
        if (conn.State != ConnectionState.Open)
            await conn.OpenAsync(ct);
        return conn;
    }

    internal static void Bind(DbCommand cmd, string name, object value)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value;
        if (value is decimal)
        {
            p.DbType = DbType.Decimal;
            p.Precision = 38;
            p.Scale = 18;
        }
        cmd.Parameters.Add(p);
    }
}

/// <summary>
/// MSSQL-backed <see cref="IReleaseDecisionStore"/>. Decisions are immutable:
/// a second save of the same id with different signed content is refused.
/// </summary>
public sealed class SqlReleaseDecisionStore(Func<DbConnection> connectionFactory) : IReleaseDecisionStore
{
    private const string Schema = "omega777";
    private static readonly JsonSerializerOptions Json = new();

    public async Task SaveAsync(ScopedReleaseDecision decision, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SET XACT_ABORT ON;
            BEGIN TRAN;
            IF NOT EXISTS (SELECT 1 FROM {Schema}.release_decisions WITH (UPDLOCK, HOLDLOCK) WHERE decision_id = @id)
                INSERT INTO {Schema}.release_decisions (decision_id, canonical_payload, decision_json, recorded_at)
                VALUES (@id, @payload, @json, SYSDATETIMEOFFSET());
            SELECT canonical_payload FROM {Schema}.release_decisions WHERE decision_id = @id;
            COMMIT;
            """;
        SqlInstructionJournal.Bind(cmd, "@id", decision.DecisionId);
        SqlInstructionJournal.Bind(cmd, "@payload", decision.CanonicalPayload());
        SqlInstructionJournal.Bind(cmd, "@json", JsonSerializer.Serialize(decision, Json));
        var stored = (string)(await cmd.ExecuteScalarAsync(ct))!;
        if (!string.Equals(stored, decision.CanonicalPayload(), StringComparison.Ordinal))
            throw new InvalidOperationException($"release decision {decision.DecisionId} already recorded with different content");
    }

    public async Task<ScopedReleaseDecision?> GetAsync(string decisionId, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT decision_json FROM {Schema}.release_decisions WHERE decision_id = @id;";
        SqlInstructionJournal.Bind(cmd, "@id", decisionId);
        return await cmd.ExecuteScalarAsync(ct) is string json
            ? JsonSerializer.Deserialize<ScopedReleaseDecision>(json, Json)
            : null;
    }
}

/// <summary>MSSQL-backed <see cref="IRouteRegistry"/>, shared by every replica.</summary>
public sealed class SqlRouteRegistry(Func<DbConnection> connectionFactory) : IRouteRegistry
{
    private const string Schema = "omega777";
    private static readonly JsonSerializerOptions Json = new();

    public async Task<RouteActivation?> GetAsync(string routeId, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT activation_json FROM {Schema}.route_activations WHERE route_id = @id;";
        SqlInstructionJournal.Bind(cmd, "@id", routeId);
        return await cmd.ExecuteScalarAsync(ct) is string json
            ? JsonSerializer.Deserialize<RouteActivation>(json, Json)
            : null;
    }

    public async Task SaveAsync(RouteActivation activation, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SET XACT_ABORT ON;
            BEGIN TRAN;
            UPDATE {Schema}.route_activations WITH (UPDLOCK, HOLDLOCK)
               SET state = @state, activation_json = @json, changed_at = @at
             WHERE route_id = @id;
            IF @@ROWCOUNT = 0
                INSERT INTO {Schema}.route_activations (route_id, state, activation_json, changed_at)
                VALUES (@id, @state, @json, @at);
            COMMIT;
            """;
        SqlInstructionJournal.Bind(cmd, "@id", activation.RouteId);
        SqlInstructionJournal.Bind(cmd, "@state", activation.State.ToString());
        SqlInstructionJournal.Bind(cmd, "@json", JsonSerializer.Serialize(activation, Json));
        SqlInstructionJournal.Bind(cmd, "@at", activation.ChangedAtUtc);
        await cmd.ExecuteNonQueryAsync(ct);
    }
}

/// <summary>MSSQL-backed <see cref="IRouteFindingStore"/>. Findings are cleared, never deleted.</summary>
public sealed class SqlRouteFindingStore(Func<DbConnection> connectionFactory) : IRouteFindingStore
{
    private const string Schema = "omega777";
    private static readonly JsonSerializerOptions Json = new();

    public async Task AddAsync(RouteAssuranceFinding finding, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        // PK violation surfaces as an error: a finding id is recorded once.
        cmd.CommandText = $"""
            INSERT INTO {Schema}.route_findings
                (finding_id, route_id, failed_condition, observed_at, evidence_ref, cleared_at, finding_json)
            VALUES (@id, @route, @cond, @at, @ev, NULL, @json);
            """;
        SqlInstructionJournal.Bind(cmd, "@id", finding.FindingId);
        SqlInstructionJournal.Bind(cmd, "@route", finding.RouteId);
        SqlInstructionJournal.Bind(cmd, "@cond", finding.FailedCondition.ToString());
        SqlInstructionJournal.Bind(cmd, "@at", finding.ObservedAtUtc);
        SqlInstructionJournal.Bind(cmd, "@ev", finding.EvidenceRef);
        SqlInstructionJournal.Bind(cmd, "@json", JsonSerializer.Serialize(finding, Json));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public Task<IReadOnlyList<RouteAssuranceFinding>> GetOpenAsync(string routeId, CancellationToken ct = default) =>
        QueryAsync($"SELECT finding_json FROM {Schema}.route_findings WHERE route_id = @route AND cleared_at IS NULL ORDER BY observed_at;", routeId, ct);

    public Task<IReadOnlyList<RouteAssuranceFinding>> GetAllAsync(string routeId, CancellationToken ct = default) =>
        QueryAsync($"SELECT finding_json FROM {Schema}.route_findings WHERE route_id = @route ORDER BY observed_at;", routeId, ct);

    public async Task ClearAsync(string findingId, DateTimeOffset clearedAtUtc, string evidenceRef, CancellationToken ct = default)
    {
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var read = conn.CreateCommand();
        read.CommandText = $"SELECT finding_json FROM {Schema}.route_findings WHERE finding_id = @id;";
        SqlInstructionJournal.Bind(read, "@id", findingId);
        var json = await read.ExecuteScalarAsync(ct) as string
                   ?? throw new KeyNotFoundException(findingId);
        var cleared = JsonSerializer.Deserialize<RouteAssuranceFinding>(json, Json)!
            with { ClearedAtUtc = clearedAtUtc, ClearingEvidenceRef = evidenceRef };

        await using var update = conn.CreateCommand();
        update.CommandText = $"""
            UPDATE {Schema}.route_findings SET cleared_at = @at, finding_json = @json
             WHERE finding_id = @id AND cleared_at IS NULL;
            """;
        SqlInstructionJournal.Bind(update, "@at", clearedAtUtc);
        SqlInstructionJournal.Bind(update, "@json", JsonSerializer.Serialize(cleared, Json));
        SqlInstructionJournal.Bind(update, "@id", findingId);
        await update.ExecuteNonQueryAsync(ct);
    }

    private async Task<IReadOnlyList<RouteAssuranceFinding>> QueryAsync(string sql, string routeId, CancellationToken ct)
    {
        var items = new List<RouteAssuranceFinding>();
        await using var conn = await SqlOmega777.OpenAsync(connectionFactory, ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        SqlInstructionJournal.Bind(cmd, "@route", routeId);
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct))
            items.Add(JsonSerializer.Deserialize<RouteAssuranceFinding>(r.GetString(0), Json)!);
        return items;
    }
}

internal static class SqlOmega777
{
    public static async Task<DbConnection> OpenAsync(Func<DbConnection> factory, CancellationToken ct)
    {
        var conn = factory();
        if (conn.State != ConnectionState.Open)
            await conn.OpenAsync(ct);
        return conn;
    }
}

/// <summary>
/// MSSQL-backed <see cref="IMandateUsageLedger"/>. The usage row is locked
/// (UPDLOCK, HOLDLOCK) for the whole reservation, so concurrent instructions
/// against one mandate serialize and can never jointly exceed the limit.
/// A reservation is idempotent per (mandate, instruction).
/// </summary>
public sealed class SqlMandateUsageLedger(Func<DbConnection> connectionFactory) : IMandateUsageLedger
{
    private const string Schema = "omega777";

    public async Task<MandateReservationOutcome> TryReserveAsync(
        string mandateId, string instructionId, decimal amount, decimal limit, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SET XACT_ABORT ON;
            BEGIN TRAN;
            IF NOT EXISTS (SELECT 1 FROM {Schema}.mandate_usage WITH (UPDLOCK, HOLDLOCK) WHERE mandate_id = @m)
                INSERT INTO {Schema}.mandate_usage (mandate_id, used) VALUES (@m, 0);
            DECLARE @result INT;
            IF EXISTS (SELECT 1 FROM {Schema}.mandate_reservations WHERE mandate_id = @m AND instruction_id = @i)
                SET @result = 1;
            ELSE
            BEGIN
                UPDATE {Schema}.mandate_usage SET used = used + @a WHERE mandate_id = @m AND used + @a <= @limit;
                IF @@ROWCOUNT = 1
                BEGIN
                    INSERT INTO {Schema}.mandate_reservations (mandate_id, instruction_id, amount, reserved_at)
                    VALUES (@m, @i, @a, SYSDATETIMEOFFSET());
                    SET @result = 0;
                END
                ELSE SET @result = 2;
            END
            COMMIT;
            SELECT @result;
            """;
        SqlInstructionJournal.Bind(cmd, "@m", mandateId);
        SqlInstructionJournal.Bind(cmd, "@i", instructionId);
        SqlInstructionJournal.Bind(cmd, "@a", amount);
        SqlInstructionJournal.Bind(cmd, "@limit", limit);
        return Convert.ToInt32(await cmd.ExecuteScalarAsync(ct)) switch
        {
            0 => MandateReservationOutcome.Reserved,
            1 => MandateReservationOutcome.AlreadyReserved,
            _ => MandateReservationOutcome.LimitExhausted,
        };
    }

    public async Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"""
            SET XACT_ABORT ON;
            BEGIN TRAN;
            DECLARE @amt DECIMAL(38,18);
            SELECT @amt = amount FROM {Schema}.mandate_reservations WITH (UPDLOCK, HOLDLOCK)
             WHERE mandate_id = @m AND instruction_id = @i;
            IF @amt IS NOT NULL
            BEGIN
                DELETE FROM {Schema}.mandate_reservations WHERE mandate_id = @m AND instruction_id = @i;
                UPDATE {Schema}.mandate_usage SET used = used - @amt WHERE mandate_id = @m;
            END
            COMMIT;
            """;
        SqlInstructionJournal.Bind(cmd, "@m", mandateId);
        SqlInstructionJournal.Bind(cmd, "@i", instructionId);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public async Task<decimal> UsedAsync(string mandateId, CancellationToken ct = default)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = $"SELECT used FROM {Schema}.mandate_usage WHERE mandate_id = @m;";
        SqlInstructionJournal.Bind(cmd, "@m", mandateId);
        return await cmd.ExecuteScalarAsync(ct) is decimal used ? used : 0m;
    }

    private async Task<DbConnection> OpenAsync(CancellationToken ct)
    {
        var conn = connectionFactory();
        if (conn.State != ConnectionState.Open)
            await conn.OpenAsync(ct);
        return conn;
    }
}
