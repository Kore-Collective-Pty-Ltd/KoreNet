using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 8: Liquidity Coverage Ratio — Ensures LCR stays above regulatory minimums after transaction.
/// </summary>
public sealed class LiquidityCoverageRatioLayer : IBankingLayer
{
    public string Name => "LiquidityCoverageRatio";
    public int Order => 8;

    private readonly ILiquidityProvider _liquidityProvider;
    private readonly ILogger<LiquidityCoverageRatioLayer> _logger;
    private const decimal MinimumLCR = 1.0m; // 100% Basel III minimum

    public LiquidityCoverageRatioLayer(ILiquidityProvider liquidityProvider, ILogger<LiquidityCoverageRatioLayer> logger)
    {
        _liquidityProvider = liquidityProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var lcr = await _liquidityProvider.GetLiquidityCoverageRatioAsync(context.Currency, cancellationToken);
            eval.DataPoints["LiquidityCoverageRatio"] = lcr.ToString("F4");
            eval.DataPoints["MinimumLCR"] = MinimumLCR.ToString("F4");

            if (lcr < MinimumLCR)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "LCR_BREACH";
                eval.ReasonDescription = $"Liquidity coverage ratio {lcr:P2} is below regulatory minimum {MinimumLCR:P2}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            if (lcr < MinimumLCR * 1.2m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "LOW_LCR_BUFFER";
                eval.ReasonDescription = $"LCR {lcr:P2} is within warning band (above {MinimumLCR:P2} but below {MinimumLCR * 1.2m:P2})";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_LCR",
                    Description = "LCR approaching regulatory minimum — monitor closely",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "LCR_OK";
            eval.ReasonDescription = $"Liquidity coverage ratio {lcr:P2} is healthy";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LCR check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "LCR_CHECK_DEGRADED";
            eval.ReasonDescription = $"LCR provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
