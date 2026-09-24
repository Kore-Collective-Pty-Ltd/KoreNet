using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Layers;

/// <summary>
/// Omega Layer 2: Teleological — Evaluates strategic alignment including
/// liquidity band positioning, objective alignment, strategic capital use,
/// corridor suitability, treasury optimization fit, and policy-directed priorities.
/// </summary>
public sealed class TeleologicalOmegaLayer : IOmegaLayer
{
    public string Name => "Teleological";
    public int Order => 2;

    private readonly ILiquidityProvider _liquidityProvider;
    private readonly ITreasuryRulesProvider _treasuryRulesProvider;
    private readonly ICorridorPolicyProvider _corridorProvider;
    private readonly ILogger<TeleologicalOmegaLayer> _logger;

    public TeleologicalOmegaLayer(
        ILiquidityProvider liquidityProvider,
        ITreasuryRulesProvider treasuryRulesProvider,
        ICorridorPolicyProvider corridorProvider,
        ILogger<TeleologicalOmegaLayer> logger)
    {
        _liquidityProvider = liquidityProvider;
        _treasuryRulesProvider = treasuryRulesProvider;
        _corridorProvider = corridorProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };
        var warnings = new List<string>();

        try
        {
            // Liquidity band positioning — is the transaction within optimal liquidity bands?
            var isWithinBand = await _liquidityProvider.IsLiquidityBandWithinThresholdAsync(
                context.Currency, context.Amount, cancellationToken);
            eval.DataPoints["LiquidityBandOk"] = isWithinBand.ToString();

            if (!isWithinBand)
            {
                warnings.Add("Transaction pushes liquidity outside optimal band positioning");
            }

            // Strategic capital use alignment
            var isStrategic = await _treasuryRulesProvider.IsStrategicCapitalUseAlignedAsync(
                context.OperationType, context.Currency, context.Amount, cancellationToken);
            eval.DataPoints["StrategicAligned"] = isStrategic.ToString();

            if (!isStrategic)
            {
                warnings.Add("Transaction does not align with strategic capital deployment objectives");
            }

            // Treasury optimization fit
            var isWithinPolicy = await _treasuryRulesProvider.IsWithinTreasuryPolicyAsync(
                context.OperationType, context.Currency, context.Amount, cancellationToken);
            eval.DataPoints["TreasuryPolicyFit"] = isWithinPolicy.ToString();

            if (!isWithinPolicy)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "TELEOLOGICAL_TREASURY_MISFIT";
                eval.ReasonDescription = "Transaction violates treasury optimization parameters";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            // Corridor suitability
            if (!string.IsNullOrEmpty(context.CorridorCode))
            {
                var isEligible = await _corridorProvider.IsCorridorEligibleAsync(
                    context.CorridorCode, context.Currency, cancellationToken);
                eval.DataPoints["CorridorSuitable"] = isEligible.ToString();

                if (!isEligible)
                {
                    warnings.Add($"Corridor {context.CorridorCode} is not optimal for {context.Currency} operations");
                }
            }

            // Policy-directed liquidity priorities
            var poolId = context.TreasuryPoolId ?? "default";
            var poolBalance = await _liquidityProvider.GetLiquidityPoolBalanceAsync(
                poolId, context.Currency, cancellationToken);
            eval.DataPoints["LiquidityPoolBalance"] = poolBalance.ToString("F2");

            // Aggregate teleological assessment
            if (warnings.Count >= 3)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "TELEOLOGICAL_MULTI_MISALIGNMENT";
                eval.ReasonDescription = $"Multiple strategic misalignments ({warnings.Count}): {string.Join("; ", warnings)}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            if (warnings.Count > 0)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "TELEOLOGICAL_ADVISORY";
                eval.ReasonDescription = string.Join("; ", warnings);
                eval.Severity = GovernanceSeverity.Medium;
                foreach (var warning in warnings)
                {
                    eval.Conditions.Add(new GovernanceCondition
                    {
                        ConditionCode = "STRATEGIC_REVIEW",
                        Description = warning,
                        Severity = GovernanceSeverity.Medium,
                        ImposedByLayer = Name,
                        IsMandatory = false
                    });
                }
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "TELEOLOGICAL_OK";
            eval.ReasonDescription = "Transaction aligns with strategic objectives";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Teleological omega layer degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "TELEOLOGICAL_DEGRADED";
            eval.ReasonDescription = $"Teleological check degraded: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
