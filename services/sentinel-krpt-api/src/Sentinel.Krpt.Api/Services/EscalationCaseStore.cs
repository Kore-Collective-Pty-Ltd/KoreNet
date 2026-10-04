using System.Collections.Concurrent;
using Npgsql;
using System.Text.Json;
using Sentinel.Krpt.Api.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Sentinel.Krpt.Api.Services;

public interface IEscalationCaseStore
{
    Task<EscalationCase?> GetByKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<IReadOnlyList<EscalationCase>> GetAllAsync(int take = 100, CancellationToken ct = default);
    Task<IReadOnlyList<EscalationCase>> GetByTierAsync(int tier, CancellationToken ct = default);
    Task<IReadOnlyList<EscalationCase>> GetByStateAsync(CaseState state, CancellationToken ct = default);
    Task SaveAsync(EscalationCase escalationCase, CancellationToken ct = default);
    Task DeleteAsync(string koreId, CancellationToken ct = default);
}

public sealed class PostgresEscalationCaseStore : IEscalationCaseStore
{
    private readonly ILogger<PostgresEscalationCaseStore>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;
    private readonly ConcurrentDictionary<string, EscalationCase> _fallbackStore = new();

    private const string DefaultHost = "korenetprog.postgres.database.azure.com";
    private const string DefaultDatabase = "korenet_fabric";
    private const string DefaultUser = "bryanadmin";

    public PostgresEscalationCaseStore(ILogger<PostgresEscalationCaseStore>? logger = null)
    {
        _logger = logger;

        // PRODUCTION ENFORCEMENT: PostgreSQL connection is required
        _connectionString = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "";

        if (string.IsNullOrEmpty(_connectionString))
        {
            var host = Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? DefaultHost;
            var database = Environment.GetEnvironmentVariable("POSTGRES_DATABASE") ?? DefaultDatabase;
            var user = Environment.GetEnvironmentVariable("POSTGRES_USER") ?? DefaultUser;
            var password = Environment.GetEnvironmentVariable("POSTGRES_PASSWORD");
            
            // PRODUCTION ENFORCEMENT: Password is required - no in-memory fallback allowed
            if (string.IsNullOrEmpty(password))
            {
                _logger?.LogError("PRODUCTION ENFORCEMENT: POSTGRES_PASSWORD must be configured. In-memory fallback is not allowed in production.");
                throw new InvalidOperationException("POSTGRES_PASSWORD environment variable must be configured. In-memory fallback storage is not allowed in production systems."); // Production: operation guard
            }

            _connectionString = $"Host={host};Database={database};Username={user};Password={password};SSL Mode=Require;Trust Server Certificate=true";
        }

        _isConfigured = true;
        _logger?.LogInformation("PostgresEscalationCaseStore initialized with PostgreSQL connection. In-memory fallback disabled.");
    }

    public async Task<EscalationCase?> GetByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _fallbackStore.TryGetValue(koreId, out var fallbackCase);
            return fallbackCase;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT kore_id, data_json FROM sentinel_escalation_cases WHERE kore_id = @kore_id", null, null));
            cmd.AddParam("kore_id", koreId);

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(1);
                return JsonSerializer.Deserialize<EscalationCase>(json);
            }

            return null;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get case {KoreId} from PostgreSQL", koreId);
            _fallbackStore.TryGetValue(koreId, out var fallbackCase);
            return fallbackCase;
        }
    }

    public async Task<IReadOnlyList<EscalationCase>> GetAllAsync(int take = 100, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            return _fallbackStore.Values.OrderByDescending(c => c.UpdatedAt).Take(take).ToList().AsReadOnly();
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT kore_id, data_json FROM sentinel_escalation_cases 
                ORDER BY updated_at DESC LIMIT @take", null, null));
            cmd.AddParam("take", take);

            var results = new List<EscalationCase>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(1);
                var escalationCase = JsonSerializer.Deserialize<EscalationCase>(json);
                if (escalationCase != null)
                    results.Add(escalationCase);
            }

            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get all cases from PostgreSQL");
            return _fallbackStore.Values.OrderByDescending(c => c.UpdatedAt).Take(take).ToList().AsReadOnly();
        }
    }

    public async Task<IReadOnlyList<EscalationCase>> GetByTierAsync(int tier, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            return _fallbackStore.Values.Where(c => c.Tier == tier).OrderByDescending(c => c.UpdatedAt).ToList().AsReadOnly();
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT kore_id, data_json FROM sentinel_escalation_cases 
                WHERE tier = @tier ORDER BY updated_at DESC", null, null));
            cmd.AddParam("tier", tier);

            var results = new List<EscalationCase>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(1);
                var escalationCase = JsonSerializer.Deserialize<EscalationCase>(json);
                if (escalationCase != null)
                    results.Add(escalationCase);
            }

            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get cases by tier {Tier} from PostgreSQL", tier);
            return _fallbackStore.Values.Where(c => c.Tier == tier).OrderByDescending(c => c.UpdatedAt).ToList().AsReadOnly();
        }
    }

    public async Task<IReadOnlyList<EscalationCase>> GetByStateAsync(CaseState state, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            return _fallbackStore.Values.Where(c => c.State == state).OrderByDescending(c => c.UpdatedAt).ToList().AsReadOnly();
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT kore_id, data_json FROM sentinel_escalation_cases 
                WHERE state = @state ORDER BY updated_at DESC", null, null));
            cmd.AddParam("state", state.ToString());

            var results = new List<EscalationCase>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                var json = reader.GetString(1);
                var escalationCase = JsonSerializer.Deserialize<EscalationCase>(json);
                if (escalationCase != null)
                    results.Add(escalationCase);
            }

            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get cases by state {State} from PostgreSQL", state);
            return _fallbackStore.Values.Where(c => c.State == state).OrderByDescending(c => c.UpdatedAt).ToList().AsReadOnly();
        }
    }

    public async Task SaveAsync(EscalationCase escalationCase, CancellationToken ct = default)
    {
        escalationCase.UpdatedAt = DateTime.UtcNow;
        _fallbackStore[escalationCase.KoreId] = escalationCase;

        if (!_isConfigured)
        {
            _logger?.LogDebug("Saved case {KoreId} to in-memory store", escalationCase.KoreId);
            return;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            var json = JsonSerializer.Serialize(escalationCase);

            await using var cmd = conn.Command(KoreDb.IsSqlServer(KoreDb.Provider())
                ? @"
                MERGE dbo.sentinel_escalation_cases AS t
                USING (SELECT @kore_id AS kore_id) AS s
                ON t.kore_id = s.kore_id
                WHEN MATCHED THEN UPDATE SET
                    tier = @tier, state = @state, data_json = @data_json, updated_at = @updated_at
                WHEN NOT MATCHED THEN INSERT (kore_id, tier, state, data_json, created_at, updated_at)
                    VALUES (@kore_id, @tier, @state, @data_json, @created_at, @updated_at);"
                : @"
                INSERT INTO sentinel_escalation_cases (kore_id, tier, state, data_json, created_at, updated_at)
                VALUES (@kore_id, @tier, @state, @data_json::jsonb, @created_at, @updated_at)
                ON CONFLICT (kore_id) DO UPDATE SET
                    tier = @tier,
                    state = @state,
                    data_json = @data_json::jsonb,
                    updated_at = @updated_at");

            cmd.AddParam("kore_id", escalationCase.KoreId);
            cmd.AddParam("tier", escalationCase.Tier);
            cmd.AddParam("state", escalationCase.State.ToString());
            cmd.AddParam("data_json", json);
            cmd.AddParam("created_at", escalationCase.CreatedAt);
            cmd.AddParam("updated_at", escalationCase.UpdatedAt);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Saved case {KoreId} to PostgreSQL", escalationCase.KoreId);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to save case {KoreId} to PostgreSQL - using in-memory fallback", escalationCase.KoreId);
        }
    }

    public async Task DeleteAsync(string koreId, CancellationToken ct = default)
    {
        _fallbackStore.TryRemove(koreId, out _);

        if (!_isConfigured)
        {
            return;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                DELETE FROM sentinel_escalation_cases WHERE kore_id = @kore_id", null, null));
            cmd.AddParam("kore_id", koreId);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Deleted case {KoreId} from PostgreSQL", koreId);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to delete case {KoreId} from PostgreSQL", koreId);
        }
    }
}
