using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 9: Systemic Exposure — Evaluates aggregate systemic risk exposure.
/// </summary>
public sealed class SystemicExposureLayer : IBankingLayer
{
    public string Name => "SystemicExposure";
    public int Order => 9;

    private readonly IExposureProvider _exposureProvider;
    private readonly ILogger<SystemicExposureLayer> _logger;

    public SystemicExposureLayer(IExposureProvider exposureProvider, ILogger<SystemicExposureLayer> logger)
    {
        _exposureProvider = exposureProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var systemicExposure = await _exposureProvider.GetSystemicExposureAsync(context.Currency, cancellationToken);
            var systemicLimit = await _exposureProvider.GetSystemicExposureLimitAsync(context.Currency, cancellationToken);
            var projectedExposure = systemicExposure + context.Amount;

            eval.DataPoints["SystemicExposure"] = systemicExposure.ToString("F2");
            eval.DataPoints["SystemicLimit"] = systemicLimit.ToString("F2");
            eval.DataPoints["ProjectedSystemicExposure"] = projectedExposure.ToString("F2");

            if (systemicLimit > 0 && projectedExposure > systemicLimit)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "SYSTEMIC_EXPOSURE_BREACH";
                eval.ReasonDescription = $"Projected systemic exposure {projectedExposure:F2} {context.Currency} exceeds limit {systemicLimit:F2}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            var utilizationRatio = systemicLimit > 0 ? projectedExposure / systemicLimit : 0m;
            eval.DataPoints["SystemicUtilization"] = utilizationRatio.ToString("F4");

            if (utilizationRatio > 0.80m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "HIGH_SYSTEMIC_UTILIZATION";
                eval.ReasonDescription = $"Systemic utilization {utilizationRatio:P2} above 80% warning threshold";
                eval.Severity = GovernanceSeverity.High;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_SYSTEMIC_EXPOSURE",
                    Description = "Systemic exposure nearing limit — escalate if trend continues",
                    Severity = GovernanceSeverity.High,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "SYSTEMIC_EXPOSURE_OK";
            eval.ReasonDescription = $"Systemic exposure within limits ({utilizationRatio:P2} utilized)";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Systemic exposure check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "SYSTEMIC_CHECK_DEGRADED";
            eval.ReasonDescription = $"Systemic exposure provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
