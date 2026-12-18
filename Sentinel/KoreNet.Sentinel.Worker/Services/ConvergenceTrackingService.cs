using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Service for tracking transactions through the convergence chain:
/// ACK → POST → SPENDABLE → DESTINATION
/// 
/// Implements hard convergence enforcement where each transition is time-bound
/// and non-optional. Only DESTINATION_CREDITED is terminal - everything else
/// must progress or escalate.
/// </summary>
public class ConvergenceTrackingService : IConvergenceTrackingService
{
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<ConvergenceTrackingService> _logger;

    private readonly Dictionary<Guid, ConvergenceTransaction> _trackedTransactions = new();
    private readonly Dictionary<Guid, ConvergenceEscalationRecord> _escalationRecords = new();
    private readonly object _lock = new();

    public ConvergenceTrackingService(
        IOptions<SentinelTieredConfig> config,
        ILogger<ConvergenceTrackingService> logger)
    {
        _config = config.Value;
        _logger = logger;
    }

    /// <summary>
    /// Gets transactions that are stalled in the convergence chain.
    /// A transaction is stalled if it has exceeded the SLA for its current stage
    /// and has not progressed to the next stage.
    /// </summary>
    public Task<IReadOnlyList<ConvergenceTransaction>> GetStalledTransactionsAsync(
        TimeSpan slaThreshold,
        int maxRecords,
        CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;

        lock (_lock)
        {
            var stalledTransactions = _trackedTransactions.Values
                .Where(t => !t.IsTerminal && !HasBeenEscalated(t.KoreId))
                .Where(t => (now - t.StageEnteredAt) >= slaThreshold)
                .OrderBy(t => t.StageEnteredAt)
                .Take(maxRecords)
                .ToList();

            _logger.LogDebug(
                "Found {Count} stalled transactions in convergence chain (SLA threshold: {SlaHours}h)",
                stalledTransactions.Count, slaThreshold.TotalHours);

            return Task.FromResult<IReadOnlyList<ConvergenceTransaction>>(stalledTransactions);
        }
    }

    /// <summary>
    /// Records that an escalation was triggered for a transaction.
    /// </summary>
    public Task RecordEscalationAsync(
        Guid koreId,
        string caseId,
        ConvergenceStage stage,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken ct = default)
    {
        var metadata = new Dictionary<string, object>
        {
            ["stage"] = stage.ToString(),
            ["triggerReason"] = triggerReason,
            ["timeInStageHours"] = timeInStage.TotalHours,
            ["slaThresholdHours"] = slaThreshold.TotalHours
        };

        var record = new ConvergenceEscalationRecord
        {
            KoreId = koreId,
            CaseId = caseId,
            TriggerType = triggerReason,
            TriggeredAt = DateTime.UtcNow,
            Metadata = metadata
        };

        record.ComputeHash();

        lock (_lock)
        {
            _escalationRecords[koreId] = record;
        }

        _logger.LogInformation(
            "Recorded convergence escalation for KoreId {KoreId}: CaseId={CaseId}, " +
            "Stage={Stage}, TriggerType={TriggerType}, Hash={Hash}",
            koreId, caseId, stage, triggerReason, record.Hash);

        return Task.CompletedTask;
    }

    public Task MarkTransactionAsEscalatedAsync(
        Guid koreId,
        string caseId,
        string ruleName,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                transaction.IsEscalated = true;

                _logger.LogInformation(
                    "Transaction {KoreId} marked as ESCALATED. CaseId={CaseId}, Rule={RuleName}",
                    koreId, caseId, ruleName);
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Registers a transaction for convergence tracking.
    /// </summary>
    public Task RegisterTransactionAsync(
        Guid koreId,
        string correlationId,
        string destinationAccount,
        string destinationBank,
        decimal amount,
        string currency,
        CancellationToken ct = default)
    {
        var transaction = new ConvergenceTransaction
        {
            KoreId = koreId,
            CorrelationId = correlationId,
            DestinationAccount = destinationAccount,
            DestinationBank = destinationBank,
            Amount = amount,
            Currency = currency,
            CurrentStage = ConvergenceStage.INITIATED,
            StageEnteredAt = DateTime.UtcNow,
            LastStageChangeAt = DateTime.UtcNow
        };

        lock (_lock)
        {
            _trackedTransactions[koreId] = transaction;
        }

        _logger.LogInformation(
            "Registered transaction {KoreId} for convergence tracking. " +
            "Destination: {Account} @ {Bank}, Amount: {Amount} {Currency}",
            koreId, destinationAccount, destinationBank, amount, currency);

        return Task.CompletedTask;
    }

    /// <summary>
    /// Updates the convergence stage for a transaction.
    /// </summary>
    public Task UpdateStageAsync(
        Guid koreId,
        ConvergenceStage newStage,
        string? holdReason = null,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                var oldStage = transaction.CurrentStage;
                
                if (newStage <= oldStage && newStage != ConvergenceStage.DESTINATION_CREDITED)
                {
                    _logger.LogWarning(
                        "Attempted to regress transaction {KoreId} from {OldStage} to {NewStage}. " +
                        "Convergence is monotonic - regression not allowed.",
                        koreId, oldStage, newStage);
                    return Task.CompletedTask;
                }

                transaction.CurrentStage = newStage;
                transaction.StageEnteredAt = DateTime.UtcNow;
                transaction.LastStageChangeAt = DateTime.UtcNow;

                if (!string.IsNullOrEmpty(holdReason))
                {
                    transaction.HoldReason = holdReason;
                    transaction.HoldStartedAt = DateTime.UtcNow;
                    
                    _logger.LogInformation(
                        "Transaction {KoreId} stage updated: {OldStage} → {NewStage} with hold reason: {HoldReason}",
                        koreId, oldStage, newStage, holdReason);
                }
                else
                {
                    transaction.HoldReason = null;
                    transaction.HoldStartedAt = null;
                    
                    _logger.LogInformation(
                        "Transaction {KoreId} stage updated: {OldStage} → {NewStage}",
                        koreId, oldStage, newStage);
                }

                if (newStage == ConvergenceStage.DESTINATION_CREDITED)
                {
                    _logger.LogInformation(
                        "CONVERGENCE COMPLETE: Transaction {KoreId} reached terminal state (DESTINATION_CREDITED). " +
                        "Total convergence time: {Hours}h",
                        koreId, (DateTime.UtcNow - transaction.StageEnteredAt).TotalHours.ToString("F1"));
                }
            }
            else
            {
                _logger.LogWarning(
                    "Attempted to update stage for untracked transaction {KoreId}",
                    koreId);
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Marks a transaction as having reached destination.
    /// </summary>
    public Task MarkDestinationCreditedAsync(
        Guid koreId,
        DateTime creditedAt,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                var totalTime = creditedAt - transaction.StageEnteredAt;
                
                transaction.CurrentStage = ConvergenceStage.DESTINATION_CREDITED;
                transaction.StageEnteredAt = creditedAt;
                transaction.LastStageChangeAt = creditedAt;
                transaction.HoldReason = null;
                transaction.HoldStartedAt = null;

                _logger.LogInformation(
                    "DESTINATION CREDITED: Transaction {KoreId} reached final destination. " +
                    "Credited at: {CreditedAt}, Total convergence time: {Hours}h. " +
                    "Finality condition met - transaction is DONE.",
                    koreId, creditedAt, totalTime.TotalHours.ToString("F1"));

                _trackedTransactions.Remove(koreId);
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Sets a hold reason for a transaction.
    /// </summary>
    public Task SetHoldReasonAsync(
        Guid koreId,
        string holdReason,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                transaction.HoldReason = holdReason;
                transaction.HoldStartedAt = DateTime.UtcNow;

                _logger.LogInformation(
                    "Hold reason set for transaction {KoreId}: {HoldReason}. " +
                    "Attribution recorded - silence is not an option.",
                    koreId, holdReason);
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Clears a hold reason for a transaction.
    /// </summary>
    public Task ClearHoldReasonAsync(
        Guid koreId,
        CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_trackedTransactions.TryGetValue(koreId, out var transaction))
            {
                var previousReason = transaction.HoldReason;
                transaction.HoldReason = null;
                transaction.HoldStartedAt = null;

                _logger.LogInformation(
                    "Hold reason cleared for transaction {KoreId}. Previous: {PreviousReason}",
                    koreId, previousReason);
            }
        }

        return Task.CompletedTask;
    }

    /// <summary>
    /// Gets convergence statistics for dashboard display.
    /// </summary>
    public Task<ConvergenceStats> GetConvergenceStatsAsync(CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;

        lock (_lock)
        {
            var stats = new ConvergenceStats
            {
                TotalTracked = _trackedTransactions.Count,
                ByStage = _trackedTransactions.Values
                    .GroupBy(t => t.CurrentStage)
                    .ToDictionary(g => g.Key.ToString(), g => g.Count()),
                Stalled = _trackedTransactions.Values.Count(t => IsStalled(t, now)),
                WithHoldReason = _trackedTransactions.Values.Count(t => !string.IsNullOrEmpty(t.HoldReason)),
                WithoutHoldReason = _trackedTransactions.Values.Count(t => 
                    string.IsNullOrEmpty(t.HoldReason) && IsStalled(t, now)),
                EscalationsTriggered = _escalationRecords.Count,
                HoldReasonBreakdown = _trackedTransactions.Values
                    .Where(t => !string.IsNullOrEmpty(t.HoldReason))
                    .GroupBy(t => t.HoldReason!)
                    .ToDictionary(g => g.Key, g => g.Count())
            };

            return Task.FromResult(stats); // Production: sync result wrapped
        }
    }

    private bool IsStalled(ConvergenceTransaction transaction, DateTime now)
    {
        var sla = GetSlaForStage(transaction.CurrentStage);
        var timeInStage = now - transaction.StageEnteredAt;
        return timeInStage >= sla;
    }

    private TimeSpan GetSlaForStage(ConvergenceStage stage)
    {
        return stage switch
        {
            ConvergenceStage.INITIATED => TimeSpan.FromHours(_config.Convergence.AckToPostHours),
            ConvergenceStage.ACK_RECEIVED => TimeSpan.FromHours(_config.Convergence.AckToPostHours),
            ConvergenceStage.POSTED => TimeSpan.FromHours(_config.Convergence.PostToSpendableHours),
            ConvergenceStage.SPENDABLE => TimeSpan.FromHours(_config.Convergence.SpendableToDestinationHours),
            ConvergenceStage.DESTINATION_CREDITED => TimeSpan.MaxValue,
            _ => TimeSpan.FromHours(_config.Timers.Tier0Hours)
        };
    }

    private bool HasBeenEscalated(Guid koreId)
    {
        return _escalationRecords.ContainsKey(koreId);
    }
}

/// <summary>
/// Record of a convergence escalation for audit purposes.
/// </summary>
public class ConvergenceEscalationRecord
{
    public Guid KoreId { get; set; }
    public string CaseId { get; set; } = string.Empty;
    public string TriggerType { get; set; } = string.Empty;
    public DateTime TriggeredAt { get; set; }
    public Dictionary<string, object> Metadata { get; set; } = new();
    public string Hash { get; set; } = string.Empty;

    public void ComputeHash()
    {
        var content = $"{KoreId}|{CaseId}|{TriggerType}|{TriggeredAt:O}|{JsonSerializer.Serialize(Metadata)}";
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
        Hash = Convert.ToHexString(bytes);
    }
}

/// <summary>
/// Statistics for convergence tracking dashboard.
/// </summary>
public class ConvergenceStats
{
    public int TotalTracked { get; set; }
    public Dictionary<string, int> ByStage { get; set; } = new();
    public int Stalled { get; set; }
    public int WithHoldReason { get; set; }
    public int WithoutHoldReason { get; set; }
    public int EscalationsTriggered { get; set; }
    public Dictionary<string, int> HoldReasonBreakdown { get; set; } = new();

    public int AtInitiated => ByStage.GetValueOrDefault(ConvergenceStage.INITIATED.ToString(), 0);
    public int AtAckReceived => ByStage.GetValueOrDefault(ConvergenceStage.ACK_RECEIVED.ToString(), 0);
    public int AtPosted => ByStage.GetValueOrDefault(ConvergenceStage.POSTED.ToString(), 0);
    public int AtSpendable => ByStage.GetValueOrDefault(ConvergenceStage.SPENDABLE.ToString(), 0);
    public int AtDestinationCredited => ByStage.GetValueOrDefault(ConvergenceStage.DESTINATION_CREDITED.ToString(), 0);
    public int WithValidHold => WithHoldReason;
    public int WithoutHold => WithoutHoldReason;
}
