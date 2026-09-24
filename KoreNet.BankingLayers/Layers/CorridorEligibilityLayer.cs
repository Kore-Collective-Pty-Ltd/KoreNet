using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 4: Corridor Eligibility — Verifies the transaction corridor is open, eligible, and not paused.
/// </summary>
public sealed class CorridorEligibilityLayer : IBankingLayer
{
    public string Name => "CorridorEligibility";
    public int Order => 4;

    private readonly ICorridorPolicyProvider _corridorProvider;
    private readonly ILogger<CorridorEligibilityLayer> _logger;

    public CorridorEligibilityLayer(ICorridorPolicyProvider corridorProvider, ILogger<CorridorEligibilityLayer> logger)
    {
        _corridorProvider = corridorProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        if (string.IsNullOrEmpty(context.CorridorCode))
        {
            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "NO_CORRIDOR";
            eval.ReasonDescription = "No corridor specified — internal operation or domestic";
            eval.Severity = GovernanceSeverity.Info;
            return eval;
        }

        try
        {
            var isPaused = await _corridorProvider.IsCorridorPausedAsync(context.CorridorCode, cancellationToken);
            if (isPaused)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "CORRIDOR_PAUSED";
                eval.ReasonDescription = $"Corridor {context.CorridorCode} is currently paused";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            var isEligible = await _corridorProvider.IsCorridorEligibleAsync(context.CorridorCode, context.Currency, cancellationToken);
            if (!isEligible)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "CORRIDOR_INELIGIBLE";
                eval.ReasonDescription = $"Corridor {context.CorridorCode} is not eligible for {context.Currency} transactions";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            var corridorLimit = await _corridorProvider.GetCorridorLimitAsync(context.CorridorCode, context.Currency, cancellationToken);
            eval.DataPoints["CorridorLimit"] = corridorLimit.ToString("F2");

            if (corridorLimit > 0 && context.Amount > corridorLimit)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "CORRIDOR_LIMIT_EXCEEDED";
                eval.ReasonDescription = $"Amount {context.Amount:F2} {context.Currency} exceeds corridor limit {corridorLimit:F2}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "CORRIDOR_ELIGIBLE";
            eval.ReasonDescription = $"Corridor {context.CorridorCode} is open and eligible";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Corridor eligibility check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "CORRIDOR_CHECK_DEGRADED";
            eval.ReasonDescription = $"Corridor policy provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
