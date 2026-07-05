using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Models;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that processes tiered escalation for payment visibility cases.
/// Implements the 6-tier escalation workflow with human gate authorization for Tier 5.
/// </summary>
public class TieredEscalationWorker : BackgroundService
{
    private readonly ITieredEscalationService _escalationService;
    private readonly SentinelTieredConfig _config;
    private readonly ILogger<TieredEscalationWorker> _logger;

    private readonly int _checkIntervalSeconds;
    private readonly int _maxCasesPerBatch;

    public TieredEscalationWorker(
        ITieredEscalationService escalationService,
        IOptions<SentinelTieredConfig> config,
        ILogger<TieredEscalationWorker> logger)
    {
        _escalationService = escalationService;
        _config = config.Value;
        _logger = logger;

        _checkIntervalSeconds = 60;
        _maxCasesPerBatch = 100;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation(
            "TieredEscalationWorker starting in {Mode} mode for environment {Environment}",
            _config.Mode, _config.Environment);

        if (_config.Mode != "LIVE")
        {
            _logger.LogWarning(
                "Sentinel is not in LIVE mode (current: {Mode}). Tiered escalation will not process cases.",
                _config.Mode);
        }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                if (_config.Mode == "LIVE")
                {
                    await ProcessEscalationCycleAsync(stoppingToken);
                }
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in tiered escalation cycle");

                if (_config.GlobalPolicies.NoSilentFailures)
                {
                    _logger.LogWarning("NoSilentFailures policy enabled - error has been logged");
                }
            }

            await Task.Delay(TimeSpan.FromSeconds(_checkIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("TieredEscalationWorker stopped");
    }

    private async Task ProcessEscalationCycleAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Starting tiered escalation cycle...");

        try
        {
            var casesDueForEscalation = await _escalationService.GetCasesDueForEscalationAsync(_maxCasesPerBatch, cancellationToken);

            if (casesDueForEscalation.Count == 0)
            {
                _logger.LogDebug("No cases due for escalation");
                return;
            }

            _logger.LogInformation("Found {Count} cases due for escalation", casesDueForEscalation.Count);

            var processedCount = 0;
            var errorCount = 0;
            var humanGateCount = 0;

            foreach (var escalationCase in casesDueForEscalation)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;

                try
                {
                    var result = await _escalationService.EscalateTierAsync(escalationCase, cancellationToken);

                    if (result.Success)
                    {
                        processedCount++;

                        if (result.RequiresHumanGate)
                        {
                            humanGateCount++;
                            _logger.LogInformation(
                                "Case {CaseId} requires human gate authorization for Tier 5. Request ID: {RequestId}",
                                escalationCase.CaseId, result.HumanGateRequest?.RequestId);
                        }
                        else
                        {
                            _logger.LogInformation(
                                "Case {CaseId} escalated to Tier {Tier} ({TierName}). Actions: {Actions}",
                                escalationCase.CaseId, result.CurrentTier, result.CurrentTierName,
                                string.Join(", ", result.ActionsExecuted));
                        }
                    }
                    else
                    {
                        errorCount++;
                        _logger.LogWarning(
                            "Failed to escalate case {CaseId}: {Error}",
                            escalationCase.CaseId, result.ErrorMessage);
                    }
                }
                catch (Exception ex)
                {
                    errorCount++;
                    _logger.LogError(ex, "Error processing escalation for case {CaseId}", escalationCase.CaseId);
                }
            }

            _logger.LogInformation(
                "Tiered escalation cycle completed. Processed: {Processed}, Errors: {Errors}, Human Gates: {HumanGates}",
                processedCount, errorCount, humanGateCount);

            if (_config.GlobalPolicies.EscalationMonotonic && errorCount > 0)
            {
                _logger.LogWarning(
                    "EscalationMonotonic policy enabled - {ErrorCount} cases failed to escalate and will be retried",
                    errorCount);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in tiered escalation cycle");
        }
    }
}
