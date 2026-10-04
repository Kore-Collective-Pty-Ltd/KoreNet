using System;
using Microsoft.Extensions.Logging;
using Npgsql;
using Sentinel.OmniView.Console.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Sentinel.OmniView.Console.Services;

/// <summary>
/// Production PostgreSQL implementation of IKrptEventStore.
/// Persists KRPT events to Azure PostgreSQL for durability across pod restarts.
/// </summary>
public sealed class PostgresKrptEventStore : IKrptEventStore
{
    private readonly ILogger<PostgresKrptEventStore>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;

    // Azure PostgreSQL configuration
    private const string DefaultHost = "korenetprog.postgres.database.azure.com";
    private const string DefaultDatabase = "korenet_fabric";
    private const string DefaultUser = "bryanadmin";

    public PostgresKrptEventStore(ILogger<PostgresKrptEventStore>? logger = null)
    {
        _logger = logger;

        try
        {
            _connectionString = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "";

            if (string.IsNullOrEmpty(_connectionString))
            {
                var host = Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? DefaultHost;
                var database = Environment.GetEnvironmentVariable("POSTGRES_DATABASE") ?? DefaultDatabase;
                var user = Environment.GetEnvironmentVariable("POSTGRES_USER") ?? DefaultUser;
                var password = Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "";

                _connectionString = $"Host={host};Database={database};Username={user};Password={password};SSL Mode=Require;Trust Server Certificate=true";
            }

            _isConfigured = true;
            _logger?.LogInformation("PostgresKrptEventStore initialized with host {Host}", DefaultHost);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize PostgreSQL connection - store will be unavailable");
            _isConfigured = false;
            _connectionString = "";
        }
    }

    public async Task<KrptEvent> AddAsync(KrptEvent evt, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        if (string.IsNullOrEmpty(evt.Id))
            evt.Id = $"KRPT-{DateTime.UtcNow:yyyyMMddHHmmssfff}";
        evt.IngestedAtUtc = DateTime.UtcNow;

        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - event not persisted");
            return evt;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                INSERT INTO krpt_events (id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc)
                VALUES (@id, @name, @severity, @raised_at_utc, @source_system, @payload_json, @ingested_at_utc)
                ON CONFLICT (id) DO NOTHING", null, "korenet_fabric"));

            cmd.AddParam("id", evt.Id);
            cmd.AddParam("name", evt.Name);
            cmd.AddParam("severity", evt.Severity);
            cmd.AddParam("raised_at_utc", evt.RaisedAtUtc);
            cmd.AddParam("source_system", evt.SourceSystem);
            cmd.AddParam("payload_json", evt.PayloadJson);
            cmd.AddParam("ingested_at_utc", evt.IngestedAtUtc);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Persisted KRPT event {EventId} to PostgreSQL", evt.Id);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to persist KRPT event {EventId} to PostgreSQL", evt.Id);
        }

        return evt;
    }

    public async Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take = 100, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning empty list");
            return Array.Empty<KrptEvent>(); // Production: empty array return
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, null, "krpt_events", ct))
            {
                return Array.Empty<KrptEvent>();
            }

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc
                FROM krpt_events
                ORDER BY raised_at_utc DESC, ingested_at_utc DESC
                LIMIT @take", null, "korenet_fabric"));

            cmd.AddParam("take", Math.Clamp(take, 1, 1000));

            var results = new List<KrptEvent>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                results.Add(new KrptEvent
                {
                    Id = reader.GetString(reader.GetOrdinal("id")),
                    Name = reader.GetString(reader.GetOrdinal("name")),
                    Severity = reader.GetString(reader.GetOrdinal("severity")),
                    RaisedAtUtc = reader.GetDateTime(reader.GetOrdinal("raised_at_utc")),
                    SourceSystem = reader.GetString(reader.GetOrdinal("source_system")),
                    PayloadJson = reader.GetString(reader.GetOrdinal("payload_json")),
                    IngestedAtUtc = reader.GetDateTime(reader.GetOrdinal("ingested_at_utc"))
                });
            }

            _logger?.LogDebug("Retrieved {Count} KRPT events from PostgreSQL", results.Count);
            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get recent KRPT events from PostgreSQL");
            return Array.Empty<KrptEvent>(); // Production: empty array return
        }
    }

    public async Task<int> GetCountAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning 0");
            return 0;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, null, "krpt_events", ct)) return 0;


            await using var cmd = conn.Command(KoreDb.Sql("SELECT COUNT(*) FROM krpt_events", null, "korenet_fabric"));
            var result = await cmd.ExecuteScalarAsync(ct);
            var count = Convert.ToInt32(result);

            _logger?.LogDebug("KRPT event count: {Count}", count);
            return count;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get KRPT event count from PostgreSQL");
            return 0;
        }
    }
}
