using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.Sentinel;
using KoreNet.Sentinel.Models;
using KoreNet.Sentinel.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Data;

/// <summary>
/// Sentinel anomaly store over Fabric.Data (<see cref="FabricDbContext"/>, fabric.sentinel_* tables).
/// Registered as a singleton, so each call resolves a scoped context. No in-memory fallback.
/// </summary>
public sealed class FabricDataAnomalyRepository : IAnomalyRepository
{
    private static readonly string[] ClosedStatuses = { "Resolved", "Dismissed", "Closed" };

    private readonly IServiceScopeFactory _scopes;
    private readonly ILogger<FabricDataAnomalyRepository> _logger;

    public FabricDataAnomalyRepository(IServiceScopeFactory scopes, ILogger<FabricDataAnomalyRepository> logger)
    {
        _scopes = scopes ?? throw new ArgumentNullException(nameof(scopes));
        _logger = logger;
    }

    public async Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var row = new SentinelAnomalyEntity
        {
            AnomalyId = anomaly.AnomalyId,
            EpochId = anomaly.EpochId,
            VaultId = anomaly.VaultId,
            AnomalyType = anomaly.AnomalyType.ToString(),
            Severity = anomaly.Severity.ToString(),
            Status = anomaly.Status.ToString(),
            Description = anomaly.Description,
            DetectedAt = anomaly.DetectedAtUtc,
            EvidenceJson = JsonSerializer.Serialize(anomaly),
        };
        db.SentinelAnomalies.Add(row);
        await db.SaveChangesAsync(ct);
        anomaly.Id = row.Id;
    }

    public async Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var row = await db.SentinelAnomalies.FirstOrDefaultAsync(a => a.AnomalyId == anomaly.AnomalyId, ct);
        if (row is null)
        {
            _logger.LogWarning("Sentinel anomaly {AnomalyId} not found; update not applied", anomaly.AnomalyId);
            return;
        }
        row.Status = anomaly.Status.ToString();
        row.EvidenceJson = JsonSerializer.Serialize(anomaly);
        await db.SaveChangesAsync(ct);
    }

    public async Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var json = await db.SentinelAnomalies.AsNoTracking()
            .Where(a => a.AnomalyId == anomalyId)
            .Select(a => a.EvidenceJson)
            .FirstOrDefaultAsync(ct);
        return Deserialize<DetectedAnomaly>(json);
    }

    public async Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var query = db.SentinelAnomalies.AsNoTracking().Where(a => !ClosedStatuses.Contains(a.Status));
        if (epochId != null)
            query = query.Where(a => a.EpochId == epochId);
        var rows = await query.OrderByDescending(a => a.DetectedAt).Select(a => a.EvidenceJson).ToListAsync(ct);
        return rows.Select(Deserialize<DetectedAnomaly>).OfType<DetectedAnomaly>().ToList();
    }

    public async Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var rows = await db.SentinelPendingTransactions.AsNoTracking()
            .Where(p => p.VaultId == vaultId && p.EpochId == epochId)
            .Select(p => p.EvidenceJson)
            .ToListAsync(ct);
        return rows.Select(Deserialize<PendingTransaction>).OfType<PendingTransaction>().ToList();
    }

    public async Task<TransactionState?> GetTransactionStateAsync(string transactionId, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var json = await db.SentinelTransactionStates.AsNoTracking()
            .Where(s => s.TransactionId == transactionId)
            .Select(s => s.StateJson)
            .FirstOrDefaultAsync(ct);
        return Deserialize<TransactionState>(json);
    }

    public async Task<LockState?> GetLockStateAsync(string transactionId, string vaultId, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var json = await db.SentinelLockStates.AsNoTracking()
            .Where(s => s.TransactionId == transactionId && s.VaultId == vaultId)
            .Select(s => s.StateJson)
            .FirstOrDefaultAsync(ct);
        return Deserialize<LockState>(json);
    }

    public async Task<BalanceState?> GetBalanceStateAsync(string vaultId, CancellationToken ct = default)
    {
        await using var scope = _scopes.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var json = await db.SentinelBalanceStates.AsNoTracking()
            .Where(s => s.VaultId == vaultId)
            .OrderByDescending(s => s.RecordedAt)
            .Select(s => s.StateJson)
            .FirstOrDefaultAsync(ct);
        return Deserialize<BalanceState>(json);
    }

    private static T? Deserialize<T>(string? json) where T : class =>
        json != null ? JsonSerializer.Deserialize<T>(json) : null;
}
