using System.Collections.Concurrent;
using KoreNet.Sentinel.Enums;
using KoreNet.Sentinel.Models;

namespace KoreNet.Sentinel.Services;

public sealed class InMemoryAnomalyRepository : IAnomalyRepository
{
    private readonly ConcurrentDictionary<string, DetectedAnomaly> _anomalies =
        new(StringComparer.Ordinal);

    public Task InsertAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        _anomalies[anomaly.AnomalyId] = anomaly;
        return Task.CompletedTask;
    }

    public Task UpdateAnomalyAsync(DetectedAnomaly anomaly, CancellationToken ct = default)
    {
        _anomalies[anomaly.AnomalyId] = anomaly;
        return Task.CompletedTask;
    }

    public Task<DetectedAnomaly?> GetAnomalyByIdAsync(string anomalyId, CancellationToken ct = default) =>
        Task.FromResult(_anomalies.TryGetValue(anomalyId, out var a) ? a : null);

    public Task<List<DetectedAnomaly>> GetActiveAnomaliesAsync(string? epochId = null, CancellationToken ct = default)
    {
        var result = _anomalies.Values
            .Where(a =>
                a.Status != AnomalyStatus.Resolved &&
                a.Status != AnomalyStatus.Dismissed &&
                a.Status != AnomalyStatus.Closed &&
                (epochId == null || a.EpochId == epochId))
            .ToList();

        return Task.FromResult(result);
    }

    public Task<List<PendingTransaction>> GetPendingTransactionsForVaultAsync(
        string vaultId, string epochId, CancellationToken ct = default) =>
        Task.FromResult(new List<PendingTransaction>());

    public Task<TransactionState?> GetTransactionStateAsync(
        string transactionId, CancellationToken ct = default) =>
        Task.FromResult<TransactionState?>(null);

    public Task<LockState?> GetLockStateAsync(
        string transactionId, string vaultId, CancellationToken ct = default) =>
        Task.FromResult<LockState?>(null);

    public Task<BalanceState?> GetBalanceStateAsync(
        string vaultId, CancellationToken ct = default) =>
        Task.FromResult<BalanceState?>(null);
}
