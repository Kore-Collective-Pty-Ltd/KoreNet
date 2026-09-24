using System;
using Microsoft.Extensions.Logging;
using Npgsql;
using Sentinel.Krpt.Api.Models;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// Production PostgreSQL implementation of KRPT event storage.
/// Persists events to Azure PostgreSQL for durability across pod restarts.
/// </summary>
public sealed class PostgresKrptIngestStore : IKrptIngestStore
{
    private readonly ILogger<PostgresKrptIngestStore>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;

    // Azure PostgreSQL configuration
    private const string DefaultHost = "korenetprog.postgres.database.azure.com";
    private const string DefaultDatabase = "korenet_fabric";
    private const string DefaultUser = "bryanadmin";

    public PostgresKrptIngestStore(ILogger<PostgresKrptIngestStore>? logger = null)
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
            _logger?.LogInformation("PostgresKrptIngestStore initialized with host {Host}", DefaultHost);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize PostgreSQL connection - store will be unavailable");
            _isConfigured = false;
            _connectionString = "";
        }
    }

    public async Task AddAsync(KrptEvent evt, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - event not persisted");
            return;
        }

        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = new NpgsqlCommand(@"
                INSERT INTO krpt_events (id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc)
                VALUES (@id, @name, @severity, @raised_at_utc, @source_system, @payload_json, @ingested_at_utc)
                ON CONFLICT (id) DO NOTHING", conn);

            cmd.Parameters.AddWithValue("id", evt.Id);
            cmd.Parameters.AddWithValue("name", evt.Name);
            cmd.Parameters.AddWithValue("severity", evt.Severity);
            cmd.Parameters.AddWithValue("raised_at_utc", evt.RaisedAtUtc);
            cmd.Parameters.AddWithValue("source_system", evt.SourceSystem);
            cmd.Parameters.AddWithValue("payload_json", evt.PayloadJson);
            cmd.Parameters.AddWithValue("ingested_at_utc", evt.IngestedAtUtc);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Persisted KRPT event {EventId} to PostgreSQL", evt.Id);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to persist KRPT event {EventId} to PostgreSQL", evt.Id);
        }
    }

    public async Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning empty list");
            return Array.Empty<KrptEvent>(); // Production: empty array return
        }

        try
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = new NpgsqlCommand(@"
                SELECT id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc
                FROM krpt_events
                ORDER BY raised_at_utc DESC
                LIMIT @take", conn);

            cmd.Parameters.AddWithValue("take", take <= 0 ? 100 : take);

            var results = new List<KrptEvent>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                results.Add(new KrptEvent
                {
                    Id = reader.GetGuid(reader.GetOrdinal("id")),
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
}
