using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 3: Counterparty Exposure — Verifies counterparty exposure limits.
/// </summary>
public sealed class CounterpartyExposureLayer : IBankingLayer
{
    public string Name => "CounterpartyExposure";
    public int Order => 3;

    private readonly IExposureProvider _exposureProvider;
    private readonly ILogger<CounterpartyExposureLayer> _logger;

    public CounterpartyExposureLayer(IExposureProvider exposureProvider, ILogger<CounterpartyExposureLayer> logger)
    {
        _exposureProvider = exposureProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        if (string.IsNullOrEmpty(context.CounterpartyId))
        {
            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "NO_COUNTERPARTY";
            eval.ReasonDescription = "No counterparty — internal operation";
            eval.Severity = GovernanceSeverity.Info;
            return eval;
        }

        try
        {
            var currentExposure = await _exposureProvider.GetCounterpartyExposureAsync(context.CounterpartyId, context.Currency, cancellationToken);
            var limit = await _exposureProvider.GetCounterpartyExposureLimitAsync(context.CounterpartyId, context.Currency, cancellationToken);
            var projectedExposure = currentExposure + context.Amount;

            eval.DataPoints["CurrentExposure"] = currentExposure.ToString("F2");
            eval.DataPoints["ExposureLimit"] = limit.ToString("F2");
            eval.DataPoints["ProjectedExposure"] = projectedExposure.ToString("F2");

            if (projectedExposure > limit)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "COUNTERPARTY_EXPOSURE_EXCEEDED";
                eval.ReasonDescription = $"Projected exposure {projectedExposure:F2} {context.Currency} exceeds limit {limit:F2}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            var utilizationRatio = limit > 0 ? projectedExposure / limit : 0m;
            eval.DataPoints["UtilizationRatio"] = utilizationRatio.ToString("F4");

            if (utilizationRatio > 0.85m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "HIGH_COUNTERPARTY_UTILIZATION";
                eval.ReasonDescription = $"Counterparty utilization {utilizationRatio:P2} is above 85% warning threshold";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_COUNTERPARTY_EXPOSURE",
                    Description = $"Counterparty {context.CounterpartyId} exposure nearing limit",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "COUNTERPARTY_EXPOSURE_OK";
            eval.ReasonDescription = $"Counterparty exposure within limits ({utilizationRatio:P2} utilized)";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Counterparty exposure check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "EXPOSURE_CHECK_DEGRADED";
            eval.ReasonDescription = $"Exposure provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
