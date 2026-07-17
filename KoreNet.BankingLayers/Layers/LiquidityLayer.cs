using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 1: Liquidity — Verifies sufficient liquidity exists for the transaction.
/// </summary>
public sealed class LiquidityLayer : IBankingLayer
{
    public string Name => "Liquidity";
    public int Order => 1;

    private readonly ILiquidityProvider _liquidityProvider;
    private readonly ILogger<LiquidityLayer> _logger;

    public LiquidityLayer(ILiquidityProvider liquidityProvider, ILogger<LiquidityLayer> logger)
    {
        _liquidityProvider = liquidityProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var vaultId = context.SourceVaultId ?? context.SourceAccountId ?? "default";
            var available = await _liquidityProvider.GetAvailableLiquidityAsync(vaultId, context.Currency, cancellationToken);

            eval.DataPoints["AvailableLiquidity"] = available.ToString("F2");
            eval.DataPoints["RequiredAmount"] = context.Amount.ToString("F2");

            if (available < context.Amount)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "INSUFFICIENT_LIQUIDITY";
                eval.ReasonDescription = $"Available liquidity {available:F2} {context.Currency} is less than required {context.Amount:F2} {context.Currency}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            var ratio = context.Amount > 0 ? available / context.Amount : decimal.MaxValue;
            eval.DataPoints["LiquidityRatio"] = ratio.ToString("F4");

            if (ratio < 1.1m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "LOW_LIQUIDITY_BUFFER";
                eval.ReasonDescription = $"Liquidity ratio {ratio:F4} is below 1.1 threshold — tight liquidity";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_LIQUIDITY",
                    Description = "Liquidity buffer is tight; monitor for subsequent transactions",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "LIQUIDITY_OK";
            eval.ReasonDescription = $"Sufficient liquidity available ({available:F2} {context.Currency})";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Liquidity check degraded for transaction {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "LIQUIDITY_CHECK_DEGRADED";
            eval.ReasonDescription = $"Liquidity provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
