using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 2: Capital Adequacy — Verifies capital adequacy ratio is maintained.
/// </summary>
public sealed class CapitalAdequacyLayer : IBankingLayer
{
    public string Name => "CapitalAdequacy";
    public int Order => 2;

    private readonly IExposureProvider _exposureProvider;
    private readonly ILogger<CapitalAdequacyLayer> _logger;
    private const decimal MinimumCapitalAdequacyRatio = 0.08m; // 8% Basel III minimum

    public CapitalAdequacyLayer(IExposureProvider exposureProvider, ILogger<CapitalAdequacyLayer> logger)
    {
        _exposureProvider = exposureProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var ratio = await _exposureProvider.GetCapitalAdequacyRatioAsync(context.Currency, cancellationToken);
            eval.DataPoints["CapitalAdequacyRatio"] = ratio.ToString("F4");
            eval.DataPoints["MinimumRequired"] = MinimumCapitalAdequacyRatio.ToString("F4");

            if (ratio < MinimumCapitalAdequacyRatio)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "CAPITAL_ADEQUACY_BREACH";
                eval.ReasonDescription = $"Capital adequacy ratio {ratio:P2} is below minimum {MinimumCapitalAdequacyRatio:P2}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            if (ratio < MinimumCapitalAdequacyRatio * 1.5m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "LOW_CAPITAL_BUFFER";
                eval.ReasonDescription = $"Capital adequacy ratio {ratio:P2} is within warning band";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_CAPITAL",
                    Description = "Capital adequacy approaching minimum threshold",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "CAPITAL_ADEQUACY_OK";
            eval.ReasonDescription = $"Capital adequacy ratio {ratio:P2} is above minimum";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Capital adequacy check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "CAPITAL_CHECK_DEGRADED";
            eval.ReasonDescription = $"Capital adequacy provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
