using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that enforces hard convergence across the complete payment chain:
/// ACK -> POST -> SPENDABLE -> DESTINATION
/// 
/// Key principles:
/// - Received != done
/// - Posted != done  
/// - DESTINATION_CREDITED = done (only terminal state)
/// - Anything else must escalate
/// 
/// Implements mandatory hold attribution:
/// - Any delay beyond SLA must be tagged as: LEGAL_HOLD, COMPLIANCE_REVIEW, TECHNICAL_PROCESSING,
///   AML_HOLD, FRAUD_PENDING, SANCTIONS_REVIEW, or REGULATORY_HOLD
/// - Untagged delays = incoherent state = automatic escalation
/// - Silence is not an option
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
            "ConvergenceEnforcementWorker starting in {Mode} mode - " +
            "HARD CONVERGENCE ENFORCEMENT: ACK({AckToPost}h) -> POST({PostToSpendable}h) -> " +
            "SPENDABLE({SpendableToDestination}h) -> DESTINATION",
            _config.Mode,
            _config.Convergence.AckToPostHours,
            _config.Convergence.PostToSpendableHours,
            _config.Convergence.SpendableToDestinationHours);

        _logger.LogInformation(
            "Finality condition: Only DESTINATION_CREDITED is terminal. " +
            "Mandatory hold attribution: {EscalateUntagged}. " +
            "Valid hold reasons: {ValidReasons}",
            _config.Convergence.EscalateUntaggedDelays ? "ENABLED" : "DISABLED",
            string.Join(", ", _config.Convergence.ValidHoldReasons));

        LogEnforcementRulesStatus();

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
                        "Sentinel not in LIVE mode (current: {Mode}). " +
                        "Convergence enforcement in shadow mode.",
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
    /// Logs the status of enforcement rules at startup.
    /// </summary>
    private void LogEnforcementRulesStatus()
    {
        var rules = _config.Convergence.EnforcementRules;

        _logger.LogInformation(
            "ENFORCEMENT RULE STATUS: {RuleName} - Enabled={Enabled}, Mode={Mode}, SLA={SlaMinutes}min",
            EnforcementRuleNames.PostedNotSpendableNoHold,
            rules.PostedNotSpendableNoHold.Enabled,
            rules.PostedNotSpendableNoHold.Mode,
            rules.PostedNotSpendableNoHold.SlaMinutes);

        _logger.LogInformation(
            "ENFORCEMENT RULE STATUS: {RuleName} - Enabled={Enabled}, Mode={Mode}, SLA={SlaMinutes}min",
            EnforcementRuleNames.DestinationNotCredited,
            rules.DestinationNotCredited.Enabled,
            rules.DestinationNotCredited.Mode,
            rules.DestinationNotCredited.SlaMinutes);

        _logger.LogInformation(
            "ENFORCEMENT RULE STATUS: {RuleName} - Enabled={Enabled}, Mode={Mode}, SLA={SlaMinutes}min, ValidHoldReasons=[{ValidReasons}]",
            EnforcementRuleNames.DelayWithoutHoldReason,
            rules.DelayWithoutHoldReason.Enabled,
            rules.DelayWithoutHoldReason.Mode,
            rules.DelayWithoutHoldReason.SlaMinutes,
            string.Join(", ", rules.DelayWithoutHoldReason.ValidHoldReasons));
    }

    /// <summary>
    /// Main enforcement cycle that detects stalled transactions and enforces convergence.
    /// </summary>
    private async Task ProcessConvergenceEnforcementCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting convergence enforcement cycle (LIVE mode - enforcement active)...");

        try
        {
            var stats = await _convergenceService.GetConvergenceStatsAsync(cancellationToken);

            _logger.LogDebug(
                "Convergence stats: Total={Total}, Initiated={Initiated}, ACK={Ack}, " +
                "Posted={Posted}, Spendable={Spendable}, Destination={Destination}, " +
                "WithHold={WithHold}, WithoutHold={WithoutHold}",
                stats.TotalTracked, stats.AtInitiated, stats.AtAckReceived,
                stats.AtPosted, stats.AtSpendable, stats.AtDestinationCredited,
                stats.WithValidHold, stats.WithoutHold);

            await ProcessStageEnforcementAsync(
                ConvergenceStage.ACK_RECEIVED,
                _config.Convergence.GetSlaForStage(1),
                "ACK_TO_POST_SLA_BREACH",
                cancellationToken);

            await ProcessStageEnforcementAsync(
                ConvergenceStage.POSTED,
                _config.Convergence.GetSlaForStage(2),
                "POST_TO_SPENDABLE_SLA_BREACH",
                cancellationToken);

            await ProcessStageEnforcementAsync(
                ConvergenceStage.SPENDABLE,
                _config.Convergence.GetSlaForStage(3),
                "SPENDABLE_TO_DESTINATION_SLA_BREACH",
                cancellationToken);

            if (_config.Convergence.EscalateUntaggedDelays)
            {
                await ProcessUntaggedDelaysAsync(cancellationToken);
            }

            // Process granular enforcement rules
            await ProcessSpendabilityEnforcementAsync(cancellationToken);
            await ProcessDestinationFinalityEnforcementAsync(cancellationToken);
            await ProcessHoldAttributionEnforcementAsync(cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in convergence enforcement cycle");
        }
    }

    /// <summary>
    /// Processes POSTED_NOT_SPENDABLE_NO_HOLD enforcement rule.
    /// Condition: transaction.state == POSTED AND spendable == false AND legal_hold == null
    /// Action: Escalate immediately (treasury + ops), generate evidence pack, mark as ESCALATED
    /// </summary>
    private async Task ProcessSpendabilityEnforcementAsync(CancellationToken cancellationToken)
    {
        var rule = _config.Convergence.EnforcementRules.PostedNotSpendableNoHold;

        if (!rule.ShouldFire())
        {
            _logger.LogDebug(
                "Rule {RuleName} is disabled or OFF. Skipping spendability enforcement.",
                rule.RuleName);
            return;
        }

        var slaThreshold = rule.GetSlaTimeSpan();
        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            slaThreshold, _maxTransactionsPerBatch, cancellationToken);

        // Filter for POSTED transactions that are not spendable and have no legal hold
        var spendabilityViolations = stalledTransactions
            .Where(t => t.CurrentStage == ConvergenceStage.POSTED &&
                       !t.IsSpendable &&
                       !t.HasLegalHold)
            .ToList();

        if (spendabilityViolations.Count == 0)
        {
            return;
        }

        var isEnforcing = rule.ShouldEnforce();
        var modeLabel = isEnforcing ? "ENFORCE" : "OBSERVE";

        _logger.LogWarning(
            "SPENDABILITY ENFORCEMENT [{Mode}]: Found {Count} transactions POSTED but NOT SPENDABLE without legal hold. " +
            "SLA: {SlaMinutes}min. Rule: {RuleName}",
            modeLabel, spendabilityViolations.Count, rule.SlaMinutes, rule.RuleName);

        foreach (var transaction in spendabilityViolations)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;

            if (isEnforcing)
            {
                _logger.LogWarning(
                    "SPENDABILITY ENFORCEMENT [ENFORCE]: Transaction {KoreId} is POSTED but NOT SPENDABLE without legal hold. " +
                    "Time in stage: {TimeInStage}min. TRIGGERING ESCALATION to {Targets}.",
                    transaction.KoreId,
                    timeInStage.TotalMinutes.ToString("F0"),
                    string.Join(", ", rule.EscalationTargets));

                await TriggerRuleBasedEscalationAsync(
                    transaction,
                    rule,
                    "POSTED_NOT_SPENDABLE_NO_HOLD",
                    timeInStage,
                    slaThreshold,
                    cancellationToken);
            }
            else
            {
                _logger.LogInformation(
                    "SPENDABILITY ENFORCEMENT [OBSERVE]: Transaction {KoreId} would be escalated. " +
                    "POSTED but NOT SPENDABLE without legal hold. Time in stage: {TimeInStage}min.",
                    transaction.KoreId,
                    timeInStage.TotalMinutes.ToString("F0"));
            }
        }
    }

    /// <summary>
    /// Processes DESTINATION_NOT_CREDITED enforcement rule.
    /// Condition: transaction.state in {ACKNOWLEDGED, POSTED} AND destination_credited == false AND SLA exceeded
    /// Action: Escalate (ops + treasury), attribute custody/intermediary hop, generate evidence pack
    /// </summary>
    private async Task ProcessDestinationFinalityEnforcementAsync(CancellationToken cancellationToken)
    {
        var rule = _config.Convergence.EnforcementRules.DestinationNotCredited;

        if (!rule.ShouldFire())
        {
            _logger.LogDebug(
                "Rule {RuleName} is disabled or OFF. Skipping destination finality enforcement.",
                rule.RuleName);
            return;
        }

        var slaThreshold = rule.GetSlaTimeSpan();
        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            slaThreshold, _maxTransactionsPerBatch, cancellationToken);

        // Filter for ACKNOWLEDGED or POSTED transactions where destination is not credited
        var destinationViolations = stalledTransactions
            .Where(t => (t.CurrentStage == ConvergenceStage.ACK_RECEIVED ||
                        t.CurrentStage == ConvergenceStage.POSTED) &&
                       !t.IsDestinationCredited)
            .ToList();

        if (destinationViolations.Count == 0)
        {
            return;
        }

        var isEnforcing = rule.ShouldEnforce();
        var modeLabel = isEnforcing ? "ENFORCE" : "OBSERVE";

        _logger.LogWarning(
            "DESTINATION FINALITY ENFORCEMENT [{Mode}]: Found {Count} transactions where destination is NOT CREDITED. " +
            "SLA: {SlaMinutes}min. Rule: {RuleName}",
            modeLabel, destinationViolations.Count, rule.SlaMinutes, rule.RuleName);

        foreach (var transaction in destinationViolations)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;

            if (isEnforcing)
            {
                _logger.LogWarning(
                    "DESTINATION FINALITY ENFORCEMENT [ENFORCE]: Transaction {KoreId} at {Stage} but destination NOT CREDITED. " +
                    "Time since ACK: {TimeInStage}min. Custody hop: {CustodyHop}. TRIGGERING ESCALATION to {Targets}.",
                    transaction.KoreId,
                    transaction.CurrentStage,
                    timeInStage.TotalMinutes.ToString("F0"),
                    transaction.CurrentCustodyHop ?? "UNKNOWN",
                    string.Join(", ", rule.EscalationTargets));

                await TriggerRuleBasedEscalationAsync(
                    transaction,
                    rule,
                    "DESTINATION_NOT_CREDITED",
                    timeInStage,
                    slaThreshold,
                    cancellationToken);
            }
            else
            {
                _logger.LogInformation(
                    "DESTINATION FINALITY ENFORCEMENT [OBSERVE]: Transaction {KoreId} would be escalated. " +
                    "At {Stage} but destination NOT CREDITED. Time since ACK: {TimeInStage}min.",
                    transaction.KoreId,
                    transaction.CurrentStage,
                    timeInStage.TotalMinutes.ToString("F0"));
            }
        }
    }

    /// <summary>
    /// Processes DELAY_WITHOUT_HOLD_REASON enforcement rule.
    /// Condition: transaction.state in {ACKNOWLEDGED, POSTED, ESCALATED} AND SLA breached
    ///            AND (hold_reason == null OR hold_reason not in {LEGAL, COMPLIANCE, TECHNICAL})
    /// Action: Immediate escalation (ops + compliance), generate evidence pack with hold attribution
    /// Eliminates silent or ambiguous "processing" states - every delay must be explicitly attributed.
    /// </summary>
    private async Task ProcessHoldAttributionEnforcementAsync(CancellationToken cancellationToken)
    {
        var rule = _config.Convergence.EnforcementRules.DelayWithoutHoldReason;

        if (!rule.ShouldFire())
        {
            _logger.LogDebug(
                "Rule {RuleName} is disabled or OFF. Skipping hold attribution enforcement.",
                rule.RuleName);
            return;
        }

        var slaThreshold = rule.GetSlaTimeSpan();
        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            slaThreshold, _maxTransactionsPerBatch, cancellationToken);

        // Filter for transactions in ACKNOWLEDGED, POSTED, or ESCALATED state
        // that have SLA breach AND (no hold reason OR invalid hold reason)
        var holdAttributionViolations = stalledTransactions
            .Where(t => (t.CurrentStage == ConvergenceStage.ACK_RECEIVED ||
                        t.CurrentStage == ConvergenceStage.POSTED ||
                        t.IsEscalated) &&
                       !rule.IsValidHoldReason(t.HoldReason))
            .ToList();

        if (holdAttributionViolations.Count == 0)
        {
            return;
        }

        var isEnforcing = rule.ShouldEnforce();
        var modeLabel = isEnforcing ? "ENFORCE" : "OBSERVE";

        _logger.LogWarning(
            "HOLD ATTRIBUTION ENFORCEMENT [{Mode}]: Found {Count} transactions with SLA breach but NO VALID HOLD REASON. " +
            "SLA: {SlaMinutes}min. Valid reasons: [{ValidReasons}]. Rule: {RuleName}",
            modeLabel, holdAttributionViolations.Count, rule.SlaMinutes,
            string.Join(", ", rule.ValidHoldReasons), rule.RuleName);

        foreach (var transaction in holdAttributionViolations)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;
            var holdReasonDisplay = string.IsNullOrEmpty(transaction.HoldReason)
                ? "NULL"
                : $"'{transaction.HoldReason}' (INVALID)";

            if (isEnforcing)
            {
                _logger.LogWarning(
                    "HOLD ATTRIBUTION ENFORCEMENT [ENFORCE]: Transaction {KoreId} at {Stage} has SLA breach " +
                    "but hold_reason={HoldReason}. Time in stage: {TimeInStage}min. " +
                    "Silence is not an option - TRIGGERING ESCALATION to {Targets}.",
                    transaction.KoreId,
                    transaction.CurrentStage,
                    holdReasonDisplay,
                    timeInStage.TotalMinutes.ToString("F0"),
                    string.Join(", ", rule.EscalationTargets));

                await TriggerRuleBasedEscalationAsync(
                    transaction,
                    rule,
                    "DELAY_WITHOUT_HOLD_REASON",
                    timeInStage,
                    slaThreshold,
                    cancellationToken);
            }
            else
            {
                _logger.LogInformation(
                    "HOLD ATTRIBUTION ENFORCEMENT [OBSERVE]: Transaction {KoreId} would be escalated. " +
                    "At {Stage} with SLA breach but hold_reason={HoldReason}. Time in stage: {TimeInStage}min.",
                    transaction.KoreId,
                    transaction.CurrentStage,
                    holdReasonDisplay,
                    timeInStage.TotalMinutes.ToString("F0"));
            }
        }
    }

    /// <summary>
    /// Triggers escalation based on a specific enforcement rule configuration.
    /// </summary>
    private async Task TriggerRuleBasedEscalationAsync(
        ConvergenceTransaction transaction,
        EnforcementRuleConfig rule,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken cancellationToken)
    {
        try
        {
            var existingCase = await _escalationService.GetCaseByKoreIdAsync(
                transaction.KoreId, cancellationToken);

            if (existingCase != null)
            {
                _logger.LogDebug(
                    "Transaction {KoreId} already has escalation case {CaseId} at Tier {Tier}. " +
                    "Rule {RuleName} will not create duplicate case.",
                    transaction.KoreId, existingCase.CaseId, existingCase.CurrentTier, rule.RuleName);
                return;
            }

            var escalationCase = await _escalationService.CreateCaseAsync(
                transaction.KoreId,
                transaction.CorrelationId,
                transaction.SwiftBic,
                transaction.Country,
                cancellationToken);

            // Populate transaction context so downstream channels (Bank/KORS/GBCC) can route correctly
            escalationCase.Rail = string.Empty; // Rail not available on ConvergenceTransaction
            escalationCase.BeneficiaryName = transaction.BeneficiaryName;
            escalationCase.BeneficiaryAccount = transaction.BeneficiaryAccount;
            escalationCase.Amount = transaction.Amount;
            escalationCase.Currency = transaction.Currency;

            _logger.LogWarning(
                "RULE-BASED ESCALATION CASE CREATED: {CaseId} for KoreId {KoreId}. " +
                "Rule: {RuleName}, Trigger: {TriggerReason}. " +
                "Targets: {Targets}. Evidence pack: {GenerateEvidence}. Mark escalated: {MarkEscalated}. " +
                "Tier 0 (OBSERVATION) entered. Next escalation at: {NextEscalation}",
                escalationCase.CaseId,
                transaction.KoreId,
                rule.RuleName,
                triggerReason,
                string.Join(", ", rule.EscalationTargets),
                rule.GenerateEvidencePack,
                rule.MarkAsEscalated,
                escalationCase.NextEscalationAt);

            await _convergenceService.RecordEscalationAsync(
                transaction.KoreId,
                escalationCase.CaseId,
                transaction.CurrentStage,
                triggerReason,
                timeInStage,
                slaThreshold,
                cancellationToken);

            // Mark transaction as ESCALATED if configured
            if (rule.MarkAsEscalated)
            {
                await _convergenceService.MarkTransactionAsEscalatedAsync(
                    transaction.KoreId,
                    escalationCase.CaseId,
                    rule.RuleName,
                    cancellationToken);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Error triggering rule-based escalation for transaction {KoreId} (Rule: {RuleName})",
                transaction.KoreId, rule.RuleName);
        }
    }

    /// <summary>
    /// Processes enforcement for a specific convergence stage.
    /// </summary>
    private async Task ProcessStageEnforcementAsync(
        ConvergenceStage stage,
        TimeSpan slaThreshold,
        string triggerReason,
        CancellationToken cancellationToken)
    {
        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            slaThreshold, _maxTransactionsPerBatch, cancellationToken);

        var transactionsAtStage = stalledTransactions
            .Where(t => t.CurrentStage == stage)
            .ToList();

        if (transactionsAtStage.Count == 0)
        {
            return;
        }

        _logger.LogWarning(
            "HARD CONVERGENCE BOUNDARY: Found {Count} transactions stalled at {Stage} " +
            "(SLA: {SlaHours}h)",
            transactionsAtStage.Count, stage, slaThreshold.TotalHours);

        foreach (var transaction in transactionsAtStage)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            await ProcessStalledTransactionAsync(
                transaction, stage, slaThreshold, triggerReason, cancellationToken);
        }
    }

    /// <summary>
    /// Processes a single stalled transaction and triggers escalation.
    /// </summary>
    private async Task ProcessStalledTransactionAsync(
        ConvergenceTransaction transaction,
        ConvergenceStage stage,
        TimeSpan slaThreshold,
        string triggerReason,
        CancellationToken cancellationToken)
    {
        var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;

        if (transaction.HasValidHold)
        {
            var holdDuration = DateTime.UtcNow - (transaction.HoldStartedAt ?? transaction.LastStageChangeAt);
            var maxHoldDuration = _config.Convergence.GetHoldMaxDuration(transaction.HoldReason!);

            if (holdDuration <= maxHoldDuration)
            {
                _logger.LogDebug(
                    "Transaction {KoreId} has valid hold ({HoldReason}) within SLA. " +
                    "Hold duration: {HoldDuration}h, Max: {MaxDuration}h",
                    transaction.KoreId, transaction.HoldReason,
                    holdDuration.TotalHours.ToString("F1"),
                    maxHoldDuration.TotalHours.ToString("F1"));
                return;
            }

            triggerReason = "HOLD_SLA_EXCEEDED";
            _logger.LogWarning(
                "Transaction {KoreId} hold SLA exceeded. Reason: {HoldReason}, " +
                "Duration: {HoldDuration}h, Max: {MaxDuration}h",
                transaction.KoreId, transaction.HoldReason,
                holdDuration.TotalHours.ToString("F1"),
                maxHoldDuration.TotalHours.ToString("F1"));
        }

        _logger.LogWarning(
            "CONVERGENCE ENFORCEMENT: Transaction {KoreId} stalled at {Stage}. " +
            "Time in stage: {TimeInStage}h, SLA: {SlaThreshold}h. " +
            "Beneficiary: {BeneficiaryName} ({BeneficiaryAccount}). " +
            "TRIGGERING AUTOMATIC ESCALATION.",
            transaction.KoreId, stage,
            timeInStage.TotalHours.ToString("F1"),
            slaThreshold.TotalHours.ToString("F1"),
            transaction.BeneficiaryName, transaction.BeneficiaryAccount);

        await TriggerEscalationAsync(
            transaction, stage, triggerReason, timeInStage, slaThreshold, cancellationToken);
    }

    /// <summary>
    /// Processes transactions with untagged delays (no hold reason).
    /// Untagged delays = incoherent state = automatic escalation.
    /// </summary>
    private async Task ProcessUntaggedDelaysAsync(CancellationToken cancellationToken)
    {
        var minSla = TimeSpan.FromHours(_config.Convergence.AckToPostHours);
        var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
            minSla, _maxTransactionsPerBatch, cancellationToken);

        var untaggedTransactions = stalledTransactions
            .Where(t => !t.HasValidHold && !t.IsTerminal)
            .ToList();

        if (untaggedTransactions.Count == 0)
        {
            return;
        }

        _logger.LogWarning(
            "MANDATORY HOLD ATTRIBUTION: Found {Count} transactions with untagged delays. " +
            "Silence is not an option - triggering automatic escalation.",
            untaggedTransactions.Count);

        foreach (var transaction in untaggedTransactions)
        {
            if (cancellationToken.IsCancellationRequested)
                break;

            var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;
            var slaThreshold = _config.Convergence.GetSlaForStage((int)transaction.CurrentStage);

            _logger.LogWarning(
                "UNTAGGED DELAY: Transaction {KoreId} at {Stage} without hold attribution. " +
                "Time in stage: {TimeInStage}h. This is an incoherent state.",
                transaction.KoreId, transaction.CurrentStage,
                timeInStage.TotalHours.ToString("F1"));

            await TriggerEscalationAsync(
                transaction,
                transaction.CurrentStage,
                "UNTAGGED_DELAY",
                timeInStage,
                slaThreshold,
                cancellationToken);
        }
    }

    /// <summary>
    /// Triggers escalation for a stalled transaction.
    /// </summary>
    private async Task TriggerEscalationAsync(
        ConvergenceTransaction transaction,
        ConvergenceStage stalledStage,
        string triggerReason,
        TimeSpan timeInStage,
        TimeSpan slaThreshold,
        CancellationToken cancellationToken)
    {
        try
        {
            var existingCase = await _escalationService.GetCaseByKoreIdAsync(
                transaction.KoreId, cancellationToken);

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

            // Populate transaction context so downstream channels (Bank/KORS/GBCC) can route correctly
            escalationCase.BeneficiaryName = transaction.BeneficiaryName;
            escalationCase.BeneficiaryAccount = transaction.BeneficiaryAccount;
            escalationCase.Amount = transaction.Amount;
            escalationCase.Currency = transaction.Currency;

            _logger.LogWarning(
                "ESCALATION CASE CREATED: {CaseId} for KoreId {KoreId}. " +
                "Trigger: {TriggerReason}, StalledStage: {StalledStage}. " +
                "Tier 0 (OBSERVATION) entered. Next escalation at: {NextEscalation}",
                escalationCase.CaseId,
                transaction.KoreId,
                triggerReason,
                stalledStage,
                escalationCase.NextEscalationAt);

            await _convergenceService.RecordEscalationAsync(
                transaction.KoreId,
                escalationCase.CaseId,
                stalledStage,
                triggerReason,
                timeInStage,
                slaThreshold,
                cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "Error triggering escalation for transaction {KoreId}",
                transaction.KoreId);
        }
    }

    /// <summary>
    /// Shadow mode cycle for dry-run validation without enforcement.
    /// </summary>
    private async Task ProcessShadowModeCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting convergence enforcement cycle (SHADOW mode - logging only)...");

        try
        {
            var stats = await _convergenceService.GetConvergenceStatsAsync(cancellationToken);

            if (stats.TotalTracked > 0)
            {
                _logger.LogInformation(
                    "SHADOW MODE: Convergence stats - Total={Total}, " +
                    "Non-terminal without hold={WithoutHold}. " +
                    "Would enforce in LIVE mode.",
                    stats.TotalTracked, stats.WithoutHold);
            }

            var minSla = TimeSpan.FromHours(_config.Convergence.AckToPostHours);
            var stalledTransactions = await _convergenceService.GetStalledTransactionsAsync(
                minSla, _maxTransactionsPerBatch, cancellationToken);

            if (stalledTransactions.Count > 0)
            {
                _logger.LogInformation(
                    "SHADOW MODE: Detected {Count} stalled transactions. " +
                    "Would escalate in LIVE mode.",
                    stalledTransactions.Count);

                foreach (var transaction in stalledTransactions.Take(10))
                {
                    var timeInStage = DateTime.UtcNow - transaction.LastStageChangeAt;
                    _logger.LogInformation(
                        "SHADOW MODE DETECTION: KoreId={KoreId}, Stage={Stage}, " +
                        "TimeInStage={TimeInStage}h, HasHold={HasHold}, HoldReason={HoldReason}",
                        transaction.KoreId,
                        transaction.CurrentStage,
                        timeInStage.TotalHours.ToString("F1"),
                        transaction.HasValidHold,
                        transaction.HoldReason ?? "NONE");
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in shadow mode convergence enforcement");
        }
    }
}
