using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class SignalIngestionService : ISignalIngestionService
{
    private readonly GSSCDbContext _db;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<SignalIngestionService> _logger;

    public SignalIngestionService(GSSCDbContext db, ISimulationContext simCtx, ILogger<SignalIngestionService> logger)
    {
        _db = db;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<string> IngestSignalAsync(IngestSignalRequest request)
    {
        var prefix = "GSSC-SIG";
        var signalId = $"{prefix}-{Guid.NewGuid():N}".ToUpperInvariant()[..32];
        var payloadJson = JsonSerializer.Serialize(request.Metadata ?? new Dictionary<string, object>());
        var payloadHash = ComputeHash(payloadJson);
        var signature = ComputeSignature(signalId, request.Source, request.SignalType, payloadHash);

        var isDuplicate = await _db.SystemicSignals
            .AnyAsync(s => s.Source == request.Source && s.SignalType == request.SignalType && s.PayloadHash == payloadHash);

        var signal = new SystemicSignal
        {
            SignalId = signalId,
            Source = request.Source,
            SignalType = request.SignalType,
            Category = request.Category,
            Value = request.Value,
            Unit = request.Unit,
            Severity = request.Severity,
            AssetId = request.AssetId ?? string.Empty,
            EntityId = request.EntityId ?? string.Empty,
            RailId = request.RailId ?? string.Empty,
            Jurisdiction = request.Jurisdiction ?? string.Empty,
            PayloadJson = payloadJson,
            PayloadHash = payloadHash,
            Signature = signature,
            Timestamp = DateTime.UtcNow,
            IngestedAt = DateTime.UtcNow,
            Deduplicated = isDuplicate,
            IsSimulation = false
        };

        _db.SystemicSignals.Add(signal);
        await _db.SaveChangesAsync();

        _logger.LogInformation("Ingested signal {SignalId} from {Source} type={SignalType} severity={Severity}",
            signalId, request.Source, request.SignalType, request.Severity);

        return signalId;
    }

    public async Task<int> IngestBatchAsync(List<IngestSignalRequest> requests)
    {
        var count = 0;
        foreach (var request in requests)
        {
            await IngestSignalAsync(request);
            count++;
        }
        return count;
    }

    public async Task<List<SystemicSignal>> GetSignalsAsync(string? category, string? source, DateTime? since, int limit)
    {
        var query = _db.SystemicSignals.Where(s => !s.IsSimulation);

        if (!string.IsNullOrEmpty(category))
            query = query.Where(s => s.Category == category);
        if (!string.IsNullOrEmpty(source))
            query = query.Where(s => s.Source == source);
        if (since.HasValue)
            query = query.Where(s => s.Timestamp >= since.Value);

        return await query
            .OrderByDescending(s => s.Timestamp)
            .Take(limit)
            .ToListAsync();
    }

    public async Task<List<SystemicSignal>> GetSignalsByAssetAsync(string assetId, DateTime? since, int limit)
    {
        var query = _db.SystemicSignals.Where(s => s.AssetId == assetId && !s.IsSimulation);
        if (since.HasValue)
            query = query.Where(s => s.Timestamp >= since.Value);

        return await query
            .OrderByDescending(s => s.Timestamp)
            .Take(limit)
            .ToListAsync();
    }

    private static string ComputeHash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexStringLower(bytes);
    }

    private static string ComputeSignature(string signalId, string source, string signalType, string payloadHash)
    {
        var data = $"{signalId}:{source}:{signalType}:{payloadHash}:{DateTime.UtcNow:O}";
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
