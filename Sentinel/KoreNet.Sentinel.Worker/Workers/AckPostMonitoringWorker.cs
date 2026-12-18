using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that monitors ACK→POST transitions and enforces hard SLA boundaries.
/// Implements strict time-bounded enforcement that forces POSTED status or automatically escalates.
/// Prevents banks from indefinitely holding transactions in limbo states (received/processing/suspense).
/// </summary>
public class AckPostMonitoringWorker : BackgroundService
{
    private readonly ITieredEscalationService _escalationService;
    private readonly IAckPostMonitoringService _monitoringService;
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<AckPostMonitoringWorker> _logger;

    private readonly int _checkIntervalSeconds;
    private readonly int _maxTransactionsPerBatch;

    public AckPostMonitoringWorker(
        ITieredEscalationService escalationService,
        IAckPostMonitoringService monitoringService,
        IOptions<SentinelTieredConfig> config,
        ILogger<AckPostMonitoringWorker> logger)
    {
        _escalationService = escalationService;
        _monitoringService = monitoringService;
        _config = config.Value;
        _logger = logger;

        _checkIntervalSeconds = 60;
        _maxTransactionsPerBatch = 100;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "AckPostMonitoringWorker starting in {Mode} mode - HARD SLA BOUNDARY ENFORCEMENT ENABLED",
            _config.Mode);

        _logger.LogInformation(
            "ACK→POST SLA Timer: {Hours}h | Auto-Escalation: ENABLED | Limbo State Detection: ACTIVE",
            _config.Timers.Tier0Hours);

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                if (_config.Mode == "LIVE")
                {
                    await ProcessAckPostMonitoringCycleAsync(stoppingToken);
                }
                else
                {
                    _logger.LogDebug(
                        "Sentinel not in LIVE mode (current: {Mode}). ACK→POST monitoring in shadow mode.",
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
                _logger.LogError(ex, "Error in ACK→POST monitoring cycle");

                if (_config.GlobalPolicies.NoSilentFailures)
                {
                    _logger.LogCritical(
                        "NoSilentFailures policy: ACK→POST monitoring error logged for audit. " +
                        "Transaction visibility may be compromised.");
                }
            }

            await Task.Delay(TimeSpan.FromSeconds(_checkIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("AckPostMonitoringWorker stopped");
    }

    /// <summary>
    /// Main monitoring cycle that detects transactions in limbo states and enforces SLA boundaries.
    /// </summary>
    private async Task ProcessAckPostMonitoringCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting ACK→POST monitoring cycle (LIVE mode - enforcement active)...");

        try
        {
            var transactionsInLimbo = await _monitoringService.GetTransactionsInLimboStateAsync(
                _maxTransactionsPerBatch, cancellationToken);

            if (transactionsInLimbo.Count == 0)
            {
                _logger.LogDebug("No transactions in limbo state detected");
                return;
            }

            _logger.LogWarning(
                "HARD SLA BOUNDARY: Found {Count} transactions in limbo state (ACK received, POST missing)",
                transactionsInLimbo.Count);

            var escalatedCount = 0;
            var alreadyTrackedCount = 0;
            var errorCount = 0;

            foreach (var transaction in transactionsInLimbo)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;

                try
                {
                    var result = await ProcessLimboTransactionAsync(transaction, cancellationToken);

                    if (result.WasEscalated)
                        escalatedCount++;
                    else if (result.AlreadyTracked)
                        alreadyTrackedCount++;
                }
                catch (Exception ex)
                {
                    errorCount++;
                    _logger.LogError(ex,
                        "Error processing limbo transaction {KoreId} - SLA enforcement may be delayed",
                        transaction.KoreId);
                }
            }

            _logger.LogInformation(
                "ACK→POST monitoring cycle completed. " +
                "Escalated: {Escalated}, Already Tracked: {AlreadyTracked}, Errors: {Errors}",
                escalatedCount, alreadyTrackedCount, errorCount);

            if (escalatedCount > 0)
            {
                _logger.LogWarning(
                    "HARD SLA BOUNDARY ENFORCED: {Count} transactions auto-escalated due to missing POST",
                    escalatedCount);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in ACK→POST monitoring cycle");
        }
    }

    /// <summary>
    /// Shadow mode cycle for dry-run validation without enforcement.
    /// </summary>
    private async Task ProcessShadowModeCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting ACK→POST monitoring cycle (SHADOW mode - logging only)...");

        try
        {
            var transactionsInLimbo = await _monitoringService.GetTransactionsInLimboStateAsync(
                _maxTransactionsPerBatch, cancellationToken);

            if (transactionsInLimbo.Count > 0)
            {
                _logger.LogInformation(
                    "SHADOW MODE: Detected {Count} transactions in limbo state. " +
                    "Would escalate in LIVE mode. Exit criteria met: ACK-without-POST detected.",
                    transactionsInLimbo.Count);

                foreach (var transaction in transactionsInLimbo)
                {
                    _logger.LogInformation(
                        "SHADOW MODE DETECTION: KoreId={KoreId}, Status={Status}, " +
                        "AckReceivedAt={AckTime}, TimeSinceAck={TimeSinceAck}h, SlaThreshold={Sla}h",
                        transaction.KoreId,
                        transaction.CurrentStatus,
                        transaction.AckReceivedAt,
                        (DateTime.UtcNow - transaction.AckReceivedAt).TotalHours.ToString("F1"),
                        _config.Timers.Tier0Hours);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in shadow mode ACK→POST monitoring");
        }
    }

    /// <summary>
    /// Processes a single transaction in limbo state and triggers escalation if SLA is breached.
    /// </summary>
    private async Task<LimboProcessingResult> ProcessLimboTransactionAsync(
        LimboTransaction transaction,
        CancellationToken cancellationToken)
    {
        var result = new LimboProcessingResult();

        var existingCase = await _escalationService.GetCaseByKoreIdAsync(transaction.KoreId, cancellationToken);
        if (existingCase != null)
        {
            result.AlreadyTracked = true;
            _logger.LogDebug(
                "Transaction {KoreId} already has escalation case {CaseId} at Tier {Tier}",
                transaction.KoreId, existingCase.CaseId, existingCase.CurrentTier);
            return result;
        }

        var timeSinceAck = DateTime.UtcNow - transaction.AckReceivedAt;
        var slaThreshold = TimeSpan.FromHours(_config.Timers.Tier0Hours);

        if (timeSinceAck < slaThreshold)
        {
            _logger.LogDebug(
                "Transaction {KoreId} within SLA window. Time since ACK: {Hours}h, Threshold: {Threshold}h",
                transaction.KoreId, timeSinceAck.TotalHours.ToString("F1"), slaThreshold.TotalHours);
            return result;
        }

        _logger.LogWarning(
            "HARD SLA BOUNDARY BREACH: Transaction {KoreId} exceeded ACK→POST SLA. " +
            "Status: {Status}, Time since ACK: {Hours}h, Threshold: {Threshold}h. " +
            "TRIGGERING AUTOMATIC ESCALATION.",
            transaction.KoreId,
            transaction.CurrentStatus,
            timeSinceAck.TotalHours.ToString("F1"),
            slaThreshold.TotalHours);

        var escalationCase = await _escalationService.CreateCaseAsync(
            transaction.KoreId,
            transaction.CorrelationId,
            transaction.SwiftBic,
            transaction.Country,
            cancellationToken);

        // Populate transaction context so downstream channels (Bank/KORS/GBCC) can route correctly.
        // Bank is set from swiftBic inside CreateCaseAsync; overlay with friendly name if available.
        if (!string.IsNullOrEmpty(transaction.Bank))
        {
            escalationCase.Bank = transaction.Bank;
        }
        escalationCase.Amount = transaction.Amount;
        escalationCase.Currency = transaction.Currency;

        _logger.LogWarning(
            "ESCALATION CASE CREATED: {CaseId} for KoreId {KoreId}. " +
            "Tier 0 (OBSERVATION) entered. Actions: start_ack_timer, correlate_ids, passive_poll_external. " +
            "Next escalation at: {NextEscalation}",
            escalationCase.CaseId,
            transaction.KoreId,
            escalationCase.NextEscalationAt);

        await _monitoringService.RecordEscalationTriggeredAsync(
            transaction.KoreId,
            escalationCase.CaseId,
            "ACK_POST_SLA_BREACH",
            new Dictionary<string, object>
            {
                ["time_since_ack_hours"] = timeSinceAck.TotalHours,
                ["sla_threshold_hours"] = slaThreshold.TotalHours,
                ["current_status"] = transaction.CurrentStatus,
                ["bank_swift_bic"] = transaction.SwiftBic ?? "UNKNOWN",
                ["trigger_condition"] = "posted_internal AND external_ack_missing",
                ["enforcement_mode"] = "HARD_SLA_BOUNDARY"
            },
            cancellationToken);

        result.WasEscalated = true;
        result.CaseId = escalationCase.CaseId;

        return result;
    }

    private class LimboProcessingResult
    {
        public bool WasEscalated { get; set; }
        public bool AlreadyTracked { get; set; }
        public string? CaseId { get; set; }
    }
}

/// <summary>
/// Represents a transaction in a limbo state (ACK received but POST missing).
/// </summary>
public class LimboTransaction
{
    public Guid KoreId { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string CurrentStatus { get; set; } = string.Empty;
    public DateTime AckReceivedAt { get; set; }
    public DateTime? PostedAt { get; set; }
    public string? SwiftBic { get; set; }
    public string? Country { get; set; }
    public string? Bank { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? Channel { get; set; }
    public List<string> AckTypesSeen { get; set; } = new();
    public string? LastBankResponse { get; set; }
}

/// <summary>
/// Service interface for ACK→POST monitoring operations.
/// </summary>
public interface IAckPostMonitoringService
{
    /// <summary>
    /// Gets transactions that are in limbo state (ACK received, POST missing, SLA potentially breached).
    /// </summary>
    Task<IReadOnlyList<LimboTransaction>> GetTransactionsInLimboStateAsync(
        int maxRecords = 100,
        CancellationToken ct = default);

    /// <summary>
    /// Records that an escalation was triggered for a transaction.
    /// </summary>
    Task RecordEscalationTriggeredAsync(
        Guid koreId,
        string caseId,
        string triggerReason,
        Dictionary<string, object> metadata,
        CancellationToken ct = default);

    /// <summary>
    /// Gets the count of transactions currently in limbo state.
    /// </summary>
    Task<int> GetLimboTransactionCountAsync(CancellationToken ct = default);

    /// <summary>
    /// Checks if a specific transaction is in limbo state.
    /// </summary>
    Task<bool> IsTransactionInLimboAsync(Guid koreId, CancellationToken ct = default);
}
