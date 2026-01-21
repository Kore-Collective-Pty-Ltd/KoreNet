using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that enforces hard convergence across the complete payment chain:
/// ACK → POST → SPENDABLE → DESTINATION
/// 
/// Each transition is time-bound and non-optional. Any break in the chain triggers
/// automatic escalation. This prevents banks from parking funds at intermediate stages.
/// 
/// Finality Condition:
/// - Received ≠ done
/// - Posted ≠ done
/// - Spendable ≠ done
/// - DESTINATION CREDITED = done (only terminal state)
/// </summary>
public class ConvergenceEnforcementWorker : BackgroundService
{
    private readonly ITieredEscalationService _escalationService;
    private readonly IConvergenceTrackingService _convergenceService;
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<ConvergenceEnforcementWorker> _logger;

    private readonly int _checkIntervalSeconds;
    private readonly int _maxTransactionsPerBatch;

    public ConvergenceEnforcementWorker(
        ITieredEscalationService escalationService,
        IConvergenceTrackingService convergenceService,
        IOptions<SentinelTieredConfig> config,
        ILogger<ConvergenceEnforcementWorker> logger)
    {
        _escalationService = escalationService;
        _convergenceService = convergenceService;
        _config = config.Value;
        _logger = logger;

        _checkIntervalSeconds = 60;
        _maxTransactionsPerBatch = 100;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "ConvergenceEnforcementWorker starting in {Mode} mode - HARD CONVERGENCE ENFORCEMENT ENABLED",
            _config.Mode);

        _logger.LogInformation(
            "Convergence Chain: ACK({AckSla}h) → POST({PostSla}h) → SPENDABLE({SpendSla}h) → DESTINATION({DestSla}h)",
            _config.Convergence.AckToPostHours,
            _config.Convergence.PostToSpendableHours,
            _config.Convergence.SpendableToDestinationHours,
            _config.Convergence.TotalConvergenceHours);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                if (_config.Mode == "LIVE")
                {
                    await ProcessConvergenceEnforcementCycleAsync(stoppingToken);
                }
                else
                {
                    _logger.LogDebug(
                        "Sentinel not in LIVE mode (current: {Mode}). Convergence enforcement in shadow mode.",
                        _config.Mode);
                    
                    await ProcessShadowModeCycleAsync(stoppingToken);
                }
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in convergence enforcement cycle");

                if (_config.GlobalPolicies.NoSilentFailures)
                {
                    _logger.LogCritical(
                        "NoSilentFailures policy: Convergence enforcement error logged for audit. " +
                        "Transaction finality may be compromised.");
                }
            }

            await Task.Delay(TimeSpan.FromSeconds(_checkIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("ConvergenceEnforcementWorker stopped");
    }

    /// <summary>
    /// Main enforcement cycle that checks all convergence stages and enforces SLA boundaries.
    /// </summary>
    private async Task ProcessConvergenceEnforcementCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting convergence enforcement cycle (LIVE mode - enforcement active)...");

        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            _maxTransactionsPerBatch, cancellationToken);

        if (stalledTransactions.Count == 0)
        {
            _logger.LogDebug("No stalled transactions detected in convergence chain");
            return;
        }

        _logger.LogWarning(
            "HARD CONVERGENCE ENFORCEMENT: Found {Count} transactions stalled in convergence chain",
            stalledTransactions.Count);

        var escalatedCount = 0;
        var attributionRequiredCount = 0;
        var errorCount = 0;

        foreach (var transaction in stalledTransactions)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            try
            {
                var result = await ProcessStalledTransactionAsync(transaction, cancellationToken);

                if (result.WasEscalated)
                    escalatedCount++;
                if (result.AttributionRequired)
                    attributionRequiredCount++;
            }
            catch (Exception ex)
            {
                errorCount++;
                _logger.LogError(ex,
                    "Error processing stalled transaction {KoreId} at stage {Stage}",
                    transaction.KoreId, transaction.CurrentStage);
            }
        }

        _logger.LogInformation(
            "Convergence enforcement cycle completed. " +
            "Escalated: {Escalated}, Attribution Required: {Attribution}, Errors: {Errors}",
            escalatedCount, attributionRequiredCount, errorCount);

        if (escalatedCount > 0)
        {
            _logger.LogWarning(
                "HARD CONVERGENCE ENFORCED: {Count} transactions auto-escalated due to chain break",
                escalatedCount);
        }
    }

    /// <summary>
    /// Shadow mode cycle for dry-run validation without enforcement.
    /// </summary>
    private async Task ProcessShadowModeCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting convergence enforcement cycle (SHADOW mode - logging only)...");

        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            _maxTransactionsPerBatch, cancellationToken);

        if (stalledTransactions.Count > 0)
        {
            _logger.LogInformation(
                "SHADOW MODE: Detected {Count} transactions stalled in convergence chain. " +
                "Would escalate in LIVE mode.",
                stalledTransactions.Count);

            foreach (var transaction in stalledTransactions)
            {
                _logger.LogInformation(
                    "SHADOW MODE DETECTION: KoreId={KoreId}, Stage={Stage}, " +
                    "StalledSince={StalledTime}, HoldReason={HoldReason}",
                    transaction.KoreId,
                    transaction.CurrentStage,
                    transaction.StageEnteredAt,
                    transaction.HoldReason ?? "NONE (INCOHERENT STATE)");
            }
        }
    }

    /// <summary>
    /// Processes a single stalled transaction and triggers appropriate action.
    /// </summary>
    private async Task<ConvergenceProcessingResult> ProcessStalledTransactionAsync(
        ConvergenceTransaction transaction,
        CancellationToken cancellationToken)
    {
        var result = new ConvergenceProcessingResult();

        var stageSla = GetSlaForStage(transaction.CurrentStage);
        var timeInStage = DateTime.UtcNow - transaction.StageEnteredAt;

        if (timeInStage < stageSla)
        {
            return result;
        }

        _logger.LogWarning(
            "CONVERGENCE BREACH: Transaction {KoreId} exceeded SLA at stage {Stage}. " +
            "Time in stage: {Hours}h, SLA: {Sla}h",
            transaction.KoreId,
            transaction.CurrentStage,
            timeInStage.TotalHours.ToString("F1"),
            stageSla.TotalHours);

        if (string.IsNullOrEmpty(transaction.HoldReason))
        {
            _logger.LogWarning(
                "INCOHERENT STATE: Transaction {KoreId} stalled without hold attribution. " +
                "Untagged delay = automatic escalation. Silence is not an option.",
                transaction.KoreId);

            result.AttributionRequired = true;

            await TriggerEscalationAsync(
                transaction,
                "UNTAGGED_DELAY",
                "Transaction stalled beyond SLA without hold attribution. " +
                "Upstream actor must declare: LEGAL_HOLD, COMPLIANCE_REVIEW, or TECHNICAL_PROCESSING.",
                cancellationToken);

            result.WasEscalated = true;
        }
        else if (!IsValidHoldReason(transaction.HoldReason))
        {
            _logger.LogWarning(
                "INVALID HOLD REASON: Transaction {KoreId} has unrecognized hold reason '{Reason}'. " +
                "Must be: LEGAL_HOLD, COMPLIANCE_REVIEW, or TECHNICAL_PROCESSING.",
                transaction.KoreId, transaction.HoldReason);

            await TriggerEscalationAsync(
                transaction,
                "INVALID_HOLD_REASON",
                $"Hold reason '{transaction.HoldReason}' is not valid. " +
                "Must be: LEGAL_HOLD, COMPLIANCE_REVIEW, or TECHNICAL_PROCESSING.",
                cancellationToken);

            result.WasEscalated = true;
        }
        else
        {
            var holdSla = GetHoldSlaForReason(transaction.HoldReason);
            var holdDuration = DateTime.UtcNow - (transaction.HoldStartedAt ?? transaction.StageEnteredAt);

            if (holdDuration > holdSla)
            {
                _logger.LogWarning(
                    "HOLD SLA EXCEEDED: Transaction {KoreId} held for {Reason} beyond allowed duration. " +
                    "Hold duration: {Hours}h, Hold SLA: {Sla}h",
                    transaction.KoreId, transaction.HoldReason,
                    holdDuration.TotalHours.ToString("F1"), holdSla.TotalHours);

                await TriggerEscalationAsync(
                    transaction,
                    "HOLD_SLA_EXCEEDED",
                    $"Hold reason '{transaction.HoldReason}' exceeded maximum allowed duration of {holdSla.TotalHours}h.",
                    cancellationToken);

                result.WasEscalated = true;
            }
            else
            {
                _logger.LogDebug(
                    "Transaction {KoreId} has valid hold reason '{Reason}'. " +
                    "Hold duration: {Hours}h, Hold SLA: {Sla}h. Monitoring continues.",
                    transaction.KoreId, transaction.HoldReason,
                    holdDuration.TotalHours.ToString("F1"), holdSla.TotalHours);
            }
        }

        return result;
    }

    /// <summary>
    /// Triggers escalation for a stalled transaction.
    /// </summary>
    private async Task TriggerEscalationAsync(
        ConvergenceTransaction transaction,
        string triggerType,
        string reason,
        CancellationToken cancellationToken)
    {
        var existingCase = await _escalationService.GetCaseByKoreIdAsync(transaction.KoreId, cancellationToken);
        
        if (existingCase != null)
        {
            _logger.LogDebug(
                "Transaction {KoreId} already has escalation case {CaseId} at Tier {Tier}",
                transaction.KoreId, existingCase.CaseId, existingCase.CurrentTier);
            return;
        }

        var escalationCase = await _escalationService.CreateCaseAsync(
            transaction.KoreId,
            transaction.CorrelationId,
            transaction.SwiftBic,
            transaction.Country,
            cancellationToken);

        _logger.LogWarning(
            "ESCALATION TRIGGERED: {TriggerType} for KoreId {KoreId}. " +
            "Case {CaseId} created at Tier 0. Reason: {Reason}",
            triggerType, transaction.KoreId, escalationCase.CaseId, reason);

        await _convergenceService.RecordEscalationAsync(
            transaction.KoreId,
            escalationCase.CaseId,
            triggerType,
            new Dictionary<string, object>
            {
                ["current_stage"] = transaction.CurrentStage.ToString(),
                ["time_in_stage_hours"] = (DateTime.UtcNow - transaction.StageEnteredAt).TotalHours,
                ["hold_reason"] = transaction.HoldReason ?? "NONE",
                ["trigger_type"] = triggerType,
                ["reason"] = reason,
                ["destination_account"] = transaction.DestinationAccount ?? "UNKNOWN",
                ["enforcement_mode"] = "HARD_CONVERGENCE"
            },
            cancellationToken);
    }

    /// <summary>
    /// Gets the SLA timespan for a convergence stage.
    /// </summary>
    private TimeSpan GetSlaForStage(ConvergenceStage stage)
    {
        return stage switch
        {
            ConvergenceStage.ACK_RECEIVED => TimeSpan.FromHours(_config.Convergence.AckToPostHours),
            ConvergenceStage.POSTED => TimeSpan.FromHours(_config.Convergence.PostToSpendableHours),
            ConvergenceStage.SPENDABLE => TimeSpan.FromHours(_config.Convergence.SpendableToDestinationHours),
            ConvergenceStage.DESTINATION_CREDITED => TimeSpan.MaxValue,
            _ => TimeSpan.FromHours(_config.Timers.Tier0Hours)
        };
    }

    /// <summary>
    /// Checks if a hold reason is valid.
    /// </summary>
    private bool IsValidHoldReason(string holdReason)
    {
        var validReasons = new[]
        {
            "LEGAL_HOLD",
            "COMPLIANCE_REVIEW",
            "TECHNICAL_PROCESSING",
            "AML_HOLD",
            "FRAUD_PENDING",
            "SANCTIONS_REVIEW",
            "REGULATORY_HOLD"
        };

        return validReasons.Contains(holdReason, StringComparer.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Gets the maximum hold duration for a specific hold reason.
    /// </summary>
    private TimeSpan GetHoldSlaForReason(string holdReason)
    {
        return holdReason.ToUpperInvariant() switch
        {
            "TECHNICAL_PROCESSING" => TimeSpan.FromHours(24),
            "COMPLIANCE_REVIEW" => TimeSpan.FromHours(72),
            "AML_HOLD" => TimeSpan.FromHours(120),
            "FRAUD_PENDING" => TimeSpan.FromHours(120),
            "SANCTIONS_REVIEW" => TimeSpan.FromHours(168),
            "LEGAL_HOLD" => TimeSpan.FromHours(168),
            "REGULATORY_HOLD" => TimeSpan.FromHours(336),
            _ => TimeSpan.FromHours(48)
        };
    }

    private class ConvergenceProcessingResult
    {
        public bool WasEscalated { get; set; }
        public bool AttributionRequired { get; set; }
    }
}

/// <summary>
/// Represents a transaction being tracked through the convergence chain.
/// </summary>
public class ConvergenceTransaction
{
    public Guid KoreId { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public ConvergenceStage CurrentStage { get; set; }
    public DateTime StageEnteredAt { get; set; }
    public string? HoldReason { get; set; }
    public DateTime? HoldStartedAt { get; set; }
    public string? SwiftBic { get; set; }
    public string? Country { get; set; }
    public string? DestinationAccount { get; set; }
    public string? DestinationBank { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public bool IsTerminal => CurrentStage == ConvergenceStage.DESTINATION_CREDITED;
}

/// <summary>
/// Stages in the convergence chain.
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
/// Service interface for convergence tracking operations.
/// </summary>
public interface IConvergenceTrackingService
{
    /// <summary>
    /// Gets transactions that are stalled in the convergence chain.
    /// </summary>
    Task<IReadOnlyList<ConvergenceTransaction>> GetStalledTransactionsAsync(
        int maxRecords = 100,
        CancellationToken ct = default);

    /// <summary>
    /// Records that an escalation was triggered for a transaction.
    /// </summary>
    Task RecordEscalationAsync(
        Guid koreId,
        string caseId,
        string triggerType,
        Dictionary<string, object> metadata,
        CancellationToken ct = default);

    /// <summary>
    /// Registers a transaction for convergence tracking.
    /// </summary>
    Task RegisterTransactionAsync(
        Guid koreId,
        string correlationId,
        string destinationAccount,
        string destinationBank,
        decimal amount,
        string currency,
        CancellationToken ct = default);

    /// <summary>
    /// Updates the convergence stage for a transaction.
    /// </summary>
    Task UpdateStageAsync(
        Guid koreId,
        ConvergenceStage newStage,
        string? holdReason = null,
        CancellationToken ct = default);

    /// <summary>
    /// Marks a transaction as having reached destination.
    /// </summary>
    Task MarkDestinationCreditedAsync(
        Guid koreId,
        DateTime creditedAt,
        CancellationToken ct = default);
}
