using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 11: Treasury Policy — Evaluates compliance with treasury policies and limits.
/// </summary>
public sealed class TreasuryPolicyLayer : IBankingLayer
{
    public string Name => "TreasuryPolicy";
    public int Order => 11;

    private readonly ITreasuryRulesProvider _treasuryRulesProvider;
    private readonly ILogger<TreasuryPolicyLayer> _logger;

    public TreasuryPolicyLayer(ITreasuryRulesProvider treasuryRulesProvider, ILogger<TreasuryPolicyLayer> logger)
    {
        _treasuryRulesProvider = treasuryRulesProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var isWithinPolicy = await _treasuryRulesProvider.IsWithinTreasuryPolicyAsync(
                context.OperationType, context.Currency, context.Amount, cancellationToken);

            if (!isWithinPolicy)
            {
                var limit = await _treasuryRulesProvider.GetTreasuryLimitAsync(
                    context.OperationType, context.Currency, cancellationToken);
                eval.DataPoints["TreasuryLimit"] = limit.ToString("F2");

                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "TREASURY_POLICY_VIOLATION";
                eval.ReasonDescription = $"Transaction {context.Amount:F2} {context.Currency} violates treasury policy (limit: {limit:F2})";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            var isStrategicAligned = await _treasuryRulesProvider.IsStrategicCapitalUseAlignedAsync(
                context.OperationType, context.Currency, context.Amount, cancellationToken);

            if (!isStrategicAligned)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "STRATEGIC_MISALIGNMENT";
                eval.ReasonDescription = "Transaction does not align with strategic capital use guidelines";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "TREASURY_REVIEW",
                    Description = "Treasury review required — strategic capital use misalignment",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "TREASURY_POLICY_OK";
            eval.ReasonDescription = "Transaction within treasury policy and strategic alignment";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Treasury policy check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "TREASURY_CHECK_DEGRADED";
            eval.ReasonDescription = $"Treasury rules provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
