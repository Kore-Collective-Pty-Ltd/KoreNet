using System;
using Microsoft.Extensions.Logging;
using Sentinel.Krpt.Api.Models;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace Sentinel.Krpt.Api.Services;

/// <summary>
/// Production Azure SQL implementation of KRPT event storage.
/// Persists events to Azure Azure SQL for durability across pod restarts.
/// </summary>
public sealed class SqlKrptIngestStore : IKrptIngestStore
{
    private readonly ILogger<SqlKrptIngestStore>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;


    public SqlKrptIngestStore(ILogger<SqlKrptIngestStore>? logger = null)
    {
        _logger = logger;

        try
        {
            _connectionString = KoreDb.ResolveConnectionString(null, "FabricSqlDb") ?? "";

            _isConfigured = true;
            _logger?.LogInformation("SqlKrptIngestStore initialized");
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize Azure SQL connection - store will be unavailable");
            _isConfigured = false;
            _connectionString = "";
        }
    }

    public async Task AddAsync(KrptEvent evt, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - event not persisted");
            return;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                INSERT INTO krpt_events (id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc)
                SELECT @id, @name, @severity, @raised_at_utc, @source_system, @payload_json, @ingested_at_utc
                WHERE NOT EXISTS (SELECT 1 FROM krpt_events WHERE id = @id)", null, null));

            cmd.AddParam("id", evt.Id);
            cmd.AddParam("name", evt.Name);
            cmd.AddParam("severity", evt.Severity);
            cmd.AddParam("raised_at_utc", evt.RaisedAtUtc);
            cmd.AddParam("source_system", evt.SourceSystem);
            cmd.AddParam("payload_json", evt.PayloadJson);
            cmd.AddParam("ingested_at_utc", evt.IngestedAtUtc);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Persisted KRPT event {EventId} to Azure SQL", evt.Id);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to persist KRPT event {EventId} to Azure SQL", evt.Id);
        }
    }

    public async Task<IReadOnlyList<KrptEvent>> GetRecentAsync(int take, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("Azure SQL is not configured - returning empty list");
            return Array.Empty<KrptEvent>(); // Production: empty array return
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT id, name, severity, raised_at_utc, source_system, payload_json, ingested_at_utc
                FROM krpt_events
                ORDER BY raised_at_utc DESC
                OFFSET 0 ROWS FETCH NEXT @take ROWS ONLY", null, null));

            cmd.AddParam("take", take <= 0 ? 100 : take);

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

            _logger?.LogDebug("Retrieved {Count} KRPT events from Azure SQL", results.Count);
            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get recent KRPT events from Azure SQL");
            return Array.Empty<KrptEvent>(); // Production: empty array return
        }
    }
}
