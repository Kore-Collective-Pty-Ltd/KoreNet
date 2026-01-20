using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Convergence stages for the payment chain.
/// Only DESTINATION_CREDITED is terminal - everything else must progress or escalate.
/// </summary>
public enum ConvergenceStage
{
    INITIATED = 0,
    ACK_RECEIVED = 1,
    POSTED = 2,
    SPENDABLE = 3,
    DESTINATION_CREDITED = 4
}

/// <summary>
/// Represents a transaction being tracked through the convergence chain.
/// </summary>
public class ConvergenceTransaction
{
    public Guid KoreId { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public ConvergenceStage CurrentStage { get; set; } = ConvergenceStage.INITIATED;
    public DateTime InitiatedAt { get; set; }
    public DateTime? AckReceivedAt { get; set; }
    public DateTime? PostedAt { get; set; }
    public DateTime? SpendableAt { get; set; }
    public DateTime? DestinationCreditedAt { get; set; }
    public DateTime LastStageChangeAt { get; set; }
    public string? HoldReason { get; set; }
    public string? HoldAuthority { get; set; }
    public DateTime? HoldStartedAt { get; set; }
    public string? SwiftBic { get; set; }
    public string? Country { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? BeneficiaryAccount { get; set; }
    public string? BeneficiaryName { get; set; }

    /// <summary>
    /// Whether the funds are spendable at the current stage.
    /// Funds are considered spendable only at SPENDABLE or DESTINATION_CREDITED stages.
    /// </summary>
    public bool IsSpendable { get; set; } = false;

    /// <summary>
    /// Whether the transaction has a legal hold applied.
    /// Different from HasValidHold - this specifically tracks LEGAL_HOLD reason.
    /// </summary>
    public bool HasLegalHold => HoldReason?.ToUpperInvariant() == "LEGAL_HOLD";

    /// <summary>
    /// Whether the destination has been credited.
    /// </summary>
    public bool IsDestinationCredited => CurrentStage == ConvergenceStage.DESTINATION_CREDITED;

    /// <summary>
    /// Current custody hop in the correspondent chain (for destination finality tracking).
    /// </summary>
    public string? CurrentCustodyHop { get; set; }

    /// <summary>
    /// Whether the transaction has reached terminal state.
    /// </summary>
    public bool IsTerminal => CurrentStage == ConvergenceStage.DESTINATION_CREDITED;

    /// <summary>
    /// Whether the transaction has a valid hold with proper authority.
    /// </summary>
    public bool HasValidHold => !string.IsNullOrEmpty(HoldReason) && !string.IsNullOrEmpty(HoldAuthority);

    /// <summary>
    /// Whether the transaction is marked as ESCALATED (non-terminal state).
    /// </summary>
    public bool IsEscalated { get; set; } = false;

    /// <summary>
    /// The escalation case ID if the transaction is escalated.
    /// </summary>
    public string? EscalationCaseId { get; set; }

    /// <summary>
    /// The rule that triggered the escalation.
    /// </summary>
    public string? EscalationRule { get; set; }
}

/// <summary>
/// Record of an escalation triggered by convergence enforcement.
/// </summary>
public class ConvergenceEscalationRecord
{
    public string RecordId { get; set; } = Guid.NewGuid().ToString();
    public Guid KoreId { get; set; }
    public string CaseId { get; set; } = string.Empty;
    public ConvergenceStage StalledStage { get; set; }
    public string TriggerReason { get; set; } = string.Empty;
    public TimeSpan TimeInStage { get; set; }
    public TimeSpan SlaThreshold { get; set; }
    public DateTime TriggeredAt { get; set; } = DateTime.UtcNow;
    public string? HoldReason { get; set; }
    public string? HoldAuthority { get; set; }
    public string Hash { get; set; } = string.Empty;
}

/// <summary>
/// Statistics for convergence tracking.
/// </summary>
public class ConvergenceStats
{
    public int TotalTracked { get; set; }
    public int AtInitiated { get; set; }
    public int AtAckReceived { get; set; }
    public int AtPosted { get; set; }
    public int AtSpendable { get; set; }
    public int AtDestinationCredited { get; set; }
    public int WithValidHold { get; set; }
    public int WithoutHold { get; set; }
    public int EscalationsTriggered { get; set; }
    public DateTime ComputedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Interface for convergence tracking service.
/// </summary>
public interface IConvergenceTrackingService
{
    Task<IReadOnlyList<ConvergenceTransaction>> GetStalledTransactionsAsync(
        TimeSpan slaThreshold,
        int maxRecords = 100,
        CancellationToken ct = default);

    Task RegisterTransactionAsync(
        Guid koreId,
        string correlationId,
        string? uetr,
        string? swiftBic,
        string? country,
        decimal amount,
        string currency,
        string? beneficiaryAccount,
        string? beneficiaryName,
        CancellationToken ct = default);

    Task UpdateStageAsync(
        Guid koreId,
        ConvergenceStage newStage,
        CancellationToken ct = default);

    Task MarkDestinationCreditedAsync(
        Guid koreId,
        CancellationToken ct = default);

    Task SetHoldReasonAsync(
        Guid koreId,
        string holdReason,
        string holdAuthority,
        CancellationToken ct = default);

    Task ClearHoldReasonAsync(
        Guid koreId,
        CancellationToken ct = default);

    Task RecordEscalationAsync(
        Guid koreId,
        string caseId,
        ConvergenceStage stalledStage,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken ct = default);

    Task<ConvergenceStats> GetConvergenceStatsAsync(CancellationToken ct = default);

    Task<ConvergenceTransaction?> GetTransactionAsync(Guid koreId, CancellationToken ct = default);

    /// <summary>
    /// Marks a transaction as ESCALATED (non-terminal state) due to a specific rule trigger.
    /// </summary>
    Task MarkTransactionAsEscalatedAsync(
        Guid koreId,
        string caseId,
        string ruleName,
        CancellationToken ct = default);
}

/// <summary>
/// Service for tracking transactions through the convergence chain:
/// ACK -> POST -> SPENDABLE -> DESTINATION
/// 
/// Implements mandatory hold attribution and automatic escalation for untagged delays.
/// Only DESTINATION_CREDITED is terminal - everything else must progress or escalate.
/// </summary>
public class ConvergenceTrackingService : IConvergenceTrackingService
{
    private readonly ConcurrentDictionary<Guid, ConvergenceTransaction> _transactions = new();
    private readonly ConcurrentDictionary<string, ConvergenceEscalationRecord> _escalations = new();
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<ConvergenceTrackingService> _logger;

    public ConvergenceTrackingService(
        IOptions<SentinelTieredConfig> config,
        ILogger<ConvergenceTrackingService> logger)
    {
        _config = config.Value;
        _logger = logger;
    }

    public Task<IReadOnlyList<ConvergenceTransaction>> GetStalledTransactionsAsync(
        TimeSpan slaThreshold,
        int maxRecords = 100,
        CancellationToken ct = default)
    {
        var now = DateTime.UtcNow;
        var stalledTransactions = _transactions.Values
            .Where(t => !t.IsTerminal)
            .Where(t =>
            {
                var timeInStage = now - t.LastStageChangeAt;

                if (t.HasValidHold)
                {
                    var holdDuration = now - (t.HoldStartedAt ?? t.LastStageChangeAt);
                    var maxHoldDuration = _config.Convergence.GetHoldMaxDuration(t.HoldReason!);
                    return holdDuration > maxHoldDuration;
                }

                return timeInStage > slaThreshold;
            })
            .OrderBy(t => t.LastStageChangeAt)
            .Take(maxRecords)
            .ToList();

        return Task.FromResult<IReadOnlyList<ConvergenceTransaction>>(stalledTransactions);
    }

    public Task RegisterTransactionAsync(
        Guid koreId,
        string correlationId,
        string? uetr,
        string? swiftBic,
        string? country,
        decimal amount,
        string currency,
        string? beneficiaryAccount,
        string? beneficiaryName,
        CancellationToken ct = default)
    {
        var transaction = new ConvergenceTransaction
        {
            KoreId = koreId,
            CorrelationId = correlationId,
            Uetr = uetr,
            CurrentStage = ConvergenceStage.INITIATED,
            InitiatedAt = DateTime.UtcNow,
            LastStageChangeAt = DateTime.UtcNow,
            SwiftBic = swiftBic,
            Country = country,
            Amount = amount,
            Currency = currency,
            BeneficiaryAccount = beneficiaryAccount,
            BeneficiaryName = beneficiaryName
        };

        if (_transactions.TryAdd(koreId, transaction))
        {
            _logger.LogInformation(
                "Registered transaction {KoreId} for convergence tracking. " +
                "Beneficiary: {BeneficiaryName} ({BeneficiaryAccount})",
                koreId, beneficiaryName, beneficiaryAccount);
        }

        return Task.CompletedTask;
    }

    public Task UpdateStageAsync(
        Guid koreId,
        ConvergenceStage newStage,
        CancellationToken ct = default)
    {
        if (_transactions.TryGetValue(koreId, out var transaction))
        {
            if ((int)newStage <= (int)transaction.CurrentStage)
            {
                _logger.LogWarning(
                    "Attempted to regress transaction {KoreId} from {CurrentStage} to {NewStage}. " +
                    "Convergence is monotonic - regression not allowed.",
                    koreId, transaction.CurrentStage, newStage);
                return Task.CompletedTask;
            }

            var previousStage = transaction.CurrentStage;
            transaction.CurrentStage = newStage;
            transaction.LastStageChangeAt = DateTime.UtcNow;

            switch (newStage)
            {
                case ConvergenceStage.ACK_RECEIVED:
                    transaction.AckReceivedAt = DateTime.UtcNow;
                    break;
                case ConvergenceStage.POSTED:
                    transaction.PostedAt = DateTime.UtcNow;
                    break;
                case ConvergenceStage.SPENDABLE:
                    transaction.SpendableAt = DateTime.UtcNow;
                    break;
                case ConvergenceStage.DESTINATION_CREDITED:
                    transaction.DestinationCreditedAt = DateTime.UtcNow;
                    break;
            }

            _logger.LogInformation(
                "Transaction {KoreId} progressed from {PreviousStage} to {NewStage}",
                koreId, previousStage, newStage);
        }

        return Task.CompletedTask;
    }

    public Task MarkDestinationCreditedAsync(Guid koreId, CancellationToken ct = default)
    {
        return UpdateStageAsync(koreId, ConvergenceStage.DESTINATION_CREDITED, ct);
    }

    public Task SetHoldReasonAsync(
        Guid koreId,
        string holdReason,
        string holdAuthority,
        CancellationToken ct = default)
    {
        if (!_config.Convergence.ValidHoldReasons.Contains(holdReason.ToUpperInvariant()))
        {
            _logger.LogWarning(
                "Invalid hold reason '{HoldReason}' for transaction {KoreId}. " +
                "Valid reasons: {ValidReasons}",
                holdReason, koreId, string.Join(", ", _config.Convergence.ValidHoldReasons));
            return Task.CompletedTask;
        }

        if (_transactions.TryGetValue(koreId, out var transaction))
        {
            transaction.HoldReason = holdReason.ToUpperInvariant();
            transaction.HoldAuthority = holdAuthority;
            transaction.HoldStartedAt = DateTime.UtcNow;

            _logger.LogInformation(
                "Hold set on transaction {KoreId}: Reason={HoldReason}, Authority={HoldAuthority}",
                koreId, holdReason, holdAuthority);
        }

        return Task.CompletedTask;
    }

    public Task ClearHoldReasonAsync(Guid koreId, CancellationToken ct = default)
    {
        if (_transactions.TryGetValue(koreId, out var transaction))
        {
            var previousHold = transaction.HoldReason;
            transaction.HoldReason = null;
            transaction.HoldAuthority = null;
            transaction.HoldStartedAt = null;

            _logger.LogInformation(
                "Hold cleared on transaction {KoreId}. Previous hold: {PreviousHold}",
                koreId, previousHold);
        }

        return Task.CompletedTask;
    }

    public Task RecordEscalationAsync(
        Guid koreId,
        string caseId,
        ConvergenceStage stalledStage,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken ct = default)
    {
        var transaction = _transactions.GetValueOrDefault(koreId);

        var record = new ConvergenceEscalationRecord
        {
            KoreId = koreId,
            CaseId = caseId,
            StalledStage = stalledStage,
            TriggerReason = triggerReason,
            TimeInStage = timeInStage,
            SlaThreshold = slaThreshold,
            HoldReason = transaction?.HoldReason,
            HoldAuthority = transaction?.HoldAuthority
        };

        record.Hash = ComputeRecordHash(record);
        _escalations.TryAdd(record.RecordId, record);

        _logger.LogWarning(
            "CONVERGENCE ESCALATION RECORDED: KoreId={KoreId}, CaseId={CaseId}, " +
            "StalledStage={StalledStage}, TriggerReason={TriggerReason}, " +
            "TimeInStage={TimeInStage}h, SlaThreshold={SlaThreshold}h, Hash={Hash}",
            koreId, caseId, stalledStage, triggerReason,
            timeInStage.TotalHours.ToString("F1"),
            slaThreshold.TotalHours.ToString("F1"),
            record.Hash);

        return Task.CompletedTask;
    }

    public Task<ConvergenceStats> GetConvergenceStatsAsync(CancellationToken ct = default)
    {
        var transactions = _transactions.Values.ToList();

        var stats = new ConvergenceStats
        {
            TotalTracked = transactions.Count,
            AtInitiated = transactions.Count(t => t.CurrentStage == ConvergenceStage.INITIATED),
            AtAckReceived = transactions.Count(t => t.CurrentStage == ConvergenceStage.ACK_RECEIVED),
            AtPosted = transactions.Count(t => t.CurrentStage == ConvergenceStage.POSTED),
            AtSpendable = transactions.Count(t => t.CurrentStage == ConvergenceStage.SPENDABLE),
            AtDestinationCredited = transactions.Count(t => t.CurrentStage == ConvergenceStage.DESTINATION_CREDITED),
            WithValidHold = transactions.Count(t => t.HasValidHold),
            WithoutHold = transactions.Count(t => !t.HasValidHold && !t.IsTerminal),
            EscalationsTriggered = _escalations.Count
        };

        return Task.FromResult(stats);
    }

    public Task<ConvergenceTransaction?> GetTransactionAsync(Guid koreId, CancellationToken ct = default)
    {
        _transactions.TryGetValue(koreId, out var transaction);
        return Task.FromResult(transaction);
    }

    public Task MarkTransactionAsEscalatedAsync(
        Guid koreId,
        string caseId,
        string ruleName,
        CancellationToken ct = default)
    {
        if (_transactions.TryGetValue(koreId, out var transaction))
        {
            transaction.IsEscalated = true;
            transaction.EscalationCaseId = caseId;
            transaction.EscalationRule = ruleName;

            _logger.LogWarning(
                "TRANSACTION MARKED AS ESCALATED: KoreId={KoreId}, CaseId={CaseId}, Rule={RuleName}. " +
                "Transaction is now in ESCALATED state (non-terminal).",
                koreId, caseId, ruleName);
        }
        else
        {
            _logger.LogWarning(
                "Cannot mark transaction {KoreId} as escalated - transaction not found in tracking.",
                koreId);
        }

        return Task.CompletedTask;
    }

    private static string ComputeRecordHash(ConvergenceEscalationRecord record)
    {
        var content = JsonSerializer.Serialize(new
        {
            record.RecordId,
            record.KoreId,
            record.CaseId,
            record.StalledStage,
            record.TriggerReason,
            TimeInStageHours = record.TimeInStage.TotalHours,
            SlaThresholdHours = record.SlaThreshold.TotalHours,
            record.TriggeredAt,
            record.HoldReason,
            record.HoldAuthority
        });

        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
        return Convert.ToHexString(bytes);
    }
}
