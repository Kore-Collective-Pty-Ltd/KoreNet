using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ALIE.Module.Models;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;

namespace ALIE.Module.Services;

public sealed class LiquidityTelemetryService : ILiquidityTelemetryService
{
    private readonly ILogger<LiquidityTelemetryService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IDbContextFactory<FabricDbContext> _dbFactory;

    public LiquidityTelemetryService(
        ILogger<LiquidityTelemetryService> logger,
        IAuditTrail auditTrail,
        IDbContextFactory<FabricDbContext> dbFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _dbFactory = dbFactory;
    }

    public async Task IngestSignalAsync(LiquiditySignal signal, CancellationToken ct = default)
    {
        var normalizedSignal = NormalizeSignal(signal);
        var signedSignal = SignSignal(normalizedSignal);

        await using var db = await _dbFactory.CreateDbContextAsync(ct);

        // Deduplication is enforced by the unique index on DeduplicationKey.
        var exists = await db.AlieSignals
            .AnyAsync(s => s.DeduplicationKey == signedSignal.DeduplicationKey, ct);
        if (exists)
        {
            _logger.LogDebug("Duplicate signal rejected: {SignalId}", signal.SignalId);
            return;
        }

        db.AlieSignals.Add(new LiquiditySignalEntity
        {
            SignalId = signedSignal.SignalId,
            AssetId = signedSignal.AssetId,
            Type = signedSignal.Type,
            Source = signedSignal.Source,
            Timestamp = signedSignal.Timestamp,
            DeduplicationKey = signedSignal.DeduplicationKey,
            Document = JsonSerializer.Serialize(signedSignal, AlieJson.DocumentJson)
        });

        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateException)
        {
            // Lost a race on the unique dedup key — treat as a duplicate, not an error.
            _logger.LogDebug("Duplicate signal rejected on write: {SignalId}", signedSignal.SignalId);
            return;
        }

        await _auditTrail.LogAsync("ALIE.SignalIngested", new
        {
            signalId = signedSignal.SignalId,
            assetId = signedSignal.AssetId,
            type = signedSignal.Type.ToString(),
            value = signedSignal.Value,
            source = signedSignal.Source,
            timestamp = signedSignal.Timestamp
        });

        _logger.LogInformation("Signal ingested: {SignalId} for asset {AssetId} type {Type}",
            signedSignal.SignalId, signedSignal.AssetId, signedSignal.Type);
    }

    public async Task IngestBatchAsync(IEnumerable<LiquiditySignal> signals, CancellationToken ct = default)
    {
        foreach (var signal in signals)
        {
            ct.ThrowIfCancellationRequested();
            await IngestSignalAsync(signal, ct);
        }
    }

    public async Task<IReadOnlyList<LiquiditySignal>> GetSignalsAsync(
        string assetId, SignalType? type, DateTime? since, int limit = 100, CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);

        var query = db.AlieSignals.AsNoTracking().Where(s => s.AssetId == assetId);

        if (type.HasValue)
            query = query.Where(s => s.Type == type.Value);

        if (since.HasValue)
            query = query.Where(s => s.Timestamp >= since.Value);

        var rows = await query
            .OrderByDescending(s => s.Timestamp)
            .Take(limit)
            .ToListAsync(ct);

        return rows.Select(Deserialize).ToList();
    }

    public async Task<IReadOnlyList<LiquiditySignal>> GetLatestSignalsAsync(string assetId, CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);

        var rows = await db.AlieSignals.AsNoTracking()
            .Where(s => s.AssetId == assetId)
            .ToListAsync(ct);

        return rows
            .Select(Deserialize)
            .GroupBy(s => s.Type)
            .Select(g => g.OrderByDescending(s => s.Timestamp).First())
            .ToList();
    }

    public async Task<LiquiditySignal?> GetSignalByIdAsync(string signalId, CancellationToken ct = default)
    {
        await using var db = await _dbFactory.CreateDbContextAsync(ct);
        var row = await db.AlieSignals.AsNoTracking().FirstOrDefaultAsync(s => s.SignalId == signalId, ct);
        return row is null ? null : Deserialize(row);
    }

    private static LiquiditySignal Deserialize(LiquiditySignalEntity entity)
        => JsonSerializer.Deserialize<LiquiditySignal>(entity.Document, AlieJson.DocumentJson)
           ?? new LiquiditySignal { SignalId = entity.SignalId, AssetId = entity.AssetId };

    private static LiquiditySignal NormalizeSignal(LiquiditySignal signal)
    {
        return signal with
        {
            SignalId = string.IsNullOrEmpty(signal.SignalId)
                ? $"SIG-{Guid.NewGuid():N}"
                : signal.SignalId,
            IsNormalized = true,
            Timestamp = signal.Timestamp == default ? DateTime.UtcNow : signal.Timestamp,
            DeduplicationKey = ComputeDeduplicationKey(signal)
        };
    }

    private static LiquiditySignal SignSignal(LiquiditySignal signal)
    {
        var payload = $"{signal.SignalId}:{signal.AssetId}:{signal.Type}:{signal.Value}:{signal.Timestamp:O}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        var signature = Convert.ToHexStringLower(hash);
        return signal with { Signature = signature };
    }

    private static string ComputeDeduplicationKey(LiquiditySignal signal)
    {
        if (!string.IsNullOrEmpty(signal.DeduplicationKey))
            return signal.DeduplicationKey;
        return $"{signal.AssetId}:{signal.Type}:{signal.Source}:{signal.Timestamp:O}";
    }
}
