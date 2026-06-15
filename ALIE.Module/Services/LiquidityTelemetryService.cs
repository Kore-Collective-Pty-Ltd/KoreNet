using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class LiquidityTelemetryService : ILiquidityTelemetryService
{
    private readonly ILogger<LiquidityTelemetryService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ConcurrentDictionary<string, LiquiditySignal> _signalStore = new();
    private readonly ConcurrentDictionary<string, HashSet<string>> _assetSignalIndex = new();
    private readonly ConcurrentDictionary<string, bool> _deduplicationCache = new();

    public LiquidityTelemetryService(
        ILogger<LiquidityTelemetryService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task IngestSignalAsync(LiquiditySignal signal, CancellationToken ct = default)
    {
        var deduplicationKey = ComputeDeduplicationKey(signal);
        if (!_deduplicationCache.TryAdd(deduplicationKey, true))
        {
            _logger.LogDebug("Duplicate signal rejected: {SignalId}", signal.SignalId);
            return;
        }

        var normalizedSignal = NormalizeSignal(signal);
        var signedSignal = SignSignal(normalizedSignal);

        _signalStore[signedSignal.SignalId] = signedSignal;

        var assetSignals = _assetSignalIndex.GetOrAdd(signedSignal.AssetId, _ => new HashSet<string>());
        lock (assetSignals)
        {
            assetSignals.Add(signedSignal.SignalId);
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

    public Task<IReadOnlyList<LiquiditySignal>> GetSignalsAsync(
        string assetId, SignalType? type, DateTime? since, int limit = 100, CancellationToken ct = default)
    {
        IEnumerable<LiquiditySignal> query = GetSignalsForAsset(assetId);

        if (type.HasValue)
            query = query.Where(s => s.Type == type.Value);

        if (since.HasValue)
            query = query.Where(s => s.Timestamp >= since.Value);

        IReadOnlyList<LiquiditySignal> result = query
            .OrderByDescending(s => s.Timestamp)
            .Take(limit)
            .ToList();

        return Task.FromResult(result);
    }

    public Task<IReadOnlyList<LiquiditySignal>> GetLatestSignalsAsync(string assetId, CancellationToken ct = default)
    {
        var signals = GetSignalsForAsset(assetId);

        IReadOnlyList<LiquiditySignal> result = signals
            .GroupBy(s => s.Type)
            .Select(g => g.OrderByDescending(s => s.Timestamp).First())
            .ToList();

        return Task.FromResult(result);
    }

    public Task<LiquiditySignal?> GetSignalByIdAsync(string signalId, CancellationToken ct = default)
    {
        _signalStore.TryGetValue(signalId, out var signal);
        return Task.FromResult(signal);
    }

    private IEnumerable<LiquiditySignal> GetSignalsForAsset(string assetId)
    {
        if (!_assetSignalIndex.TryGetValue(assetId, out var signalIds))
            return Enumerable.Empty<LiquiditySignal>();

        List<string> ids;
        lock (signalIds)
        {
            ids = signalIds.ToList();
        }

        return ids
            .Select(id => _signalStore.TryGetValue(id, out var s) ? s : null)
            .Where(s => s is not null)!;
    }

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
