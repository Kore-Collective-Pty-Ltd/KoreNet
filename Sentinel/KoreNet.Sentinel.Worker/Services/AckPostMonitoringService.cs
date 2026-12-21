using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Service for monitoring ACK→POST transitions and detecting transactions in limbo states.
/// Implements hard SLA boundary detection for transactions that have been acknowledged
/// but not yet posted, preventing banks from indefinitely holding transactions in
/// received/processing/suspense states.
/// </summary>
public class AckPostMonitoringService : IAckPostMonitoringService
{
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<AckPostMonitoringService> _logger;

    private readonly Dictionary<Guid, LimboTransaction> _trackedTransactions = new();
    private readonly Dictionary<Guid, EscalationTriggerRecord> _escalationRecords = new();
    private readonly object _lock = new();

    private static readonly string[] LimboStatuses = new[]
    {
        "RECEIVED",
        "ACKNOWLEDGED", 
        "ACK_RECEIVED",
        "PROCESSING",
        "IN_PROGRESS",
        "SUSPENSE",
        "PENDING",
        "HELD",
        "UNDER_REVIEW",
        "COMPLIANCE_HOLD",
        "MANUAL_REVIEW",
        "AWAITING_CONFIRMATION"
    };

    private static readonly string[] PostedStatuses = new[]
    {
        "POSTED",
        "SETTLED",
        "COMPLETED",
        "CONFIRMED",
        "CREDITED",
        "APPLIED"
    };

    public AckPostMonitoringService(
        IOptions<SentinelTieredConfig> config,
        ILogger<AckPostMonitoringService> logger)
    {
        _config = config.Value;
        _logger = logger;
    }

    /// <summary>
    /// Gets transactions that are in limbo state (ACK received, POST missing).
    /// These are transactions where the bank has acknowledged receipt but has not
    /// yet posted the funds, potentially breaching the ACK→POST SLA.
    /// </summary>
    public Task<IReadOnlyList<LimboTransaction>> GetTransactionsInLimboStateAsync(
        int maxRecords = 100,
        CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var slaThreshold = TimeSpan.FromHours(_config.Timers.Tier0Hours);

        lock (_lock)
        {
            var limboTransactions = _trackedTransactions.Values
                .Where(t => IsInLimboState(t) && !HasBeenEscalated(t.KoreId))
                .Where(t => (now - t.AckReceivedAt) >= slaThreshold)
                .OrderBy(t => t.AckReceivedAt)
                .Take(maxRecords)
                .ToList();

            _logger.LogDebug(
                "Found {Count} transactions in limbo state exceeding {Hours}h SLA threshold",
                limboTransactions.Count, slaThreshold.TotalHours);

            return Task.FromResult<IReadOnlyList<LimboTransaction>>(limboTransactions);
        }
    }

    /// <summary>
    /// Records that an escalation was triggered for a transaction.
    /// </summary>
    public Task RecordEscalationTriggeredAsync(
        Guid koreId,
        string caseId,
        string triggerReason,
        Dictionary<string, object> metadata,
        CancellationToken ct = default)
    {
        var record = new EscalationTriggerRecord
        {
            KoreId = koreId,
            CaseId = caseId,
            TriggerReason = triggerReason,
            TriggeredAt = DateTime.UtcNow,
            Metadata = metadata
        };

        record.ComputeHash();

        lock (_lock)
        {
            _escalationRecords[koreId] = record;
        }

        _logger.LogInformation(
            "Recorded escalation trigger for KoreId {KoreId}: CaseId={CaseId}, Reason={Reason}, Hash={Hash}",
            koreId, caseId, triggerReason, record.Hash);

        return Task.CompletedTask;
    }

    /// <summary>
    /// Gets the count of transactions currently in limbo state.
    /// </summary>
    public Task<int> GetLimboTransactionCountAsync(CancellationToken ct = default)
    {
        lock (_lock)
        {
            var count = _trackedTransactions.Values
                .Count(t => IsInLimboState(t) && !HasBeenEscalated(t.KoreId));
            return Task.FromResult(count); // Production: sync result wrapped
        }
    }

    /// <summary>
    /// Checks if a specific transaction is in limbo state.
    /// </summary>
    public Task<bool> IsTransactionInLimboAsync(Guid koreId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                return Task.FromResult(IsInLimboState(transaction));
            }
            return Task.FromResult(false); // Production: sync result wrapped
        }
    }

    /// <summary>
    /// Registers a transaction for ACK→POST monitoring.
    /// Called when a transaction receives an ACK but has not yet been posted.
    /// </summary>
    public Task RegisterTransactionForMonitoringAsync(
        Guid koreId,
        string correlationId,
        string currentStatus,
        DateTime ackReceivedAt,
        string? swiftBic = null,
        string? country = null,
        string? bank = null,
        decimal amount = 0,
        string currency = "USD",
        string? uetr = null,
        string? channel = null,
        CancellationToken ct = default)
    {
        var transaction = new LimboTransaction
        {
            KoreId = koreId,
            CorrelationId = correlationId,
            CurrentStatus = currentStatus,
            AckReceivedAt = ackReceivedAt,
            SwiftBic = swiftBic,
            Country = country,
            Bank = bank,
            Amount = amount,
            Currency = currency,
            Uetr = uetr,
            Channel = channel,
            AckTypesSeen = new List<string> { "INITIAL_ACK" }
        };

        lock (_lock)
        {
            _trackedTransactions[koreId] = transaction;
        }

        _logger.LogInformation(
            "Registered transaction {KoreId} for ACK→POST monitoring. " +
            "Status: {Status}, AckTime: {AckTime}, SLA deadline: {Deadline}",
            koreId, currentStatus, ackReceivedAt,
            ackReceivedAt.AddHours(_config.Timers.Tier0Hours));

        return Task.CompletedTask;
    }

    /// <summary>
    /// Updates the status of a tracked transaction.
    /// If the transaction reaches POSTED status, it is removed from limbo tracking.
    /// </summary>
    public Task UpdateTransactionStatusAsync(
        Guid koreId,
        string newStatus,
        DateTime? postedAt = null,
        string? lastBankResponse = null,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                var oldStatus = transaction.CurrentStatus;
                transaction.CurrentStatus = newStatus;
                transaction.LastBankResponse = lastBankResponse;

                if (postedAt.HasValue)
                {
                    transaction.PostedAt = postedAt;
                }

                if (IsPostedStatus(newStatus))
                {
                    _trackedTransactions.Remove(koreId);
                    _logger.LogInformation(
                        "Transaction {KoreId} reached POSTED status ({Status}). " +
                        "Removed from limbo tracking. Time to POST: {Hours}h",
                        koreId, newStatus,
                        (DateTime.UtcNow - transaction.AckReceivedAt).TotalHours.ToString("F1"));
                }
                else
                {
                    _logger.LogDebug(
                        "Transaction {KoreId} status updated: {OldStatus} → {NewStatus}. " +
                        "Still in limbo tracking.",
                        koreId, oldStatus, newStatus);
                }
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Adds an ACK type seen for a transaction.
    /// </summary>
    public Task AddAckTypeSeenAsync(
        Guid koreId,
        string ackType,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                if (!transaction.AckTypesSeen.Contains(ackType))
                {
                    transaction.AckTypesSeen.Add(ackType);
                    _logger.LogDebug(
                        "Added ACK type {AckType} for transaction {KoreId}. Total ACKs: {Count}",
                        ackType, koreId, transaction.AckTypesSeen.Count);
                }
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Gets monitoring statistics for dashboard display.
    /// </summary>
    public Task<AckPostMonitoringStats> GetMonitoringStatsAsync(CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var slaThreshold = TimeSpan.FromHours(_config.Timers.Tier0Hours);

        lock (_lock)
        {
            var stats = new AckPostMonitoringStats
            {
                TotalTracked = _trackedTransactions.Count,
                InLimboState = _trackedTransactions.Values.Count(t => IsInLimboState(t)),
                SlaBreached = _trackedTransactions.Values.Count(t => 
                    IsInLimboState(t) && (now - t.AckReceivedAt) >= slaThreshold),
                EscalationsTriggered = _escalationRecords.Count,
                SlaThresholdHours = _config.Timers.Tier0Hours,
                OldestLimboTransaction = _trackedTransactions.Values
                    .Where(t => IsInLimboState(t))
                    .OrderBy(t => t.AckReceivedAt)
                    .FirstOrDefault()?.AckReceivedAt,
                StatusBreakdown = _trackedTransactions.Values
                    .GroupBy(t => t.CurrentStatus)
                    .ToDictionary(g => g.Key, g => g.Count())
            };

            return Task.FromResult(stats); // Production: sync result wrapped
        }
    }

    private bool IsInLimboState(LimboTransaction transaction)
    {
        return LimboStatuses.Contains(transaction.CurrentStatus, StringComparer.OrdinalIgnoreCase) &&
               !transaction.PostedAt.HasValue;
    }

    private bool IsPostedStatus(string status)
    {
        return PostedStatuses.Contains(status, StringComparer.OrdinalIgnoreCase);
    }

    private bool HasBeenEscalated(Guid koreId)
    {
        return _escalationRecords.ContainsKey(koreId);
    }
}

/// <summary>
/// Record of an escalation trigger for audit purposes.
/// </summary>
public class EscalationTriggerRecord
{
    public Guid KoreId { get; set; }
    public string CaseId { get; set; } = string.Empty;
    public string TriggerReason { get; set; } = string.Empty;
    public DateTime TriggeredAt { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
    public string Hash { get; set; } = string.Empty;

    public void ComputeHash()
    {
        var content = $"{KoreId}|{CaseId}|{TriggerReason}|{TriggeredAt:O}|{JsonSerializer.Serialize(Metadata)}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
        Hash = Convert.ToHexString(bytes);
    }
}

/// <summary>
/// Statistics for ACK→POST monitoring dashboard.
/// </summary>
public class AckPostMonitoringStats
{
    public int TotalTracked { get; set; }
    public int InLimboState { get; set; }
    public int SlaBreached { get; set; }
    public int EscalationsTriggered { get; set; }
    public int SlaThresholdHours { get; set; }
    public DateTime? OldestLimboTransaction { get; set; }
    public Dictionary<string, int> StatusBreakdown { get; set; } = new();
}
