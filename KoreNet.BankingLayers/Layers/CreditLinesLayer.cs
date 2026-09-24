using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 6: Credit Lines — Verifies credit line availability for the counterparty.
/// </summary>
public sealed class CreditLinesLayer : IBankingLayer
{
    public string Name => "CreditLines";
    public int Order => 6;

    private readonly IExposureProvider _exposureProvider;
    private readonly ILogger<CreditLinesLayer> _logger;

    public CreditLinesLayer(IExposureProvider exposureProvider, ILogger<CreditLinesLayer> logger)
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
            eval.ReasonCode = "NO_CREDIT_LINE_NEEDED";
            eval.ReasonDescription = "No counterparty — credit line check not applicable";
            eval.Severity = GovernanceSeverity.Info;
            return eval;
        }

        try
        {
            var available = await _exposureProvider.GetCreditLineAvailableAsync(context.CounterpartyId, context.Currency, cancellationToken);
            var limit = await _exposureProvider.GetCreditLineLimitAsync(context.CounterpartyId, context.Currency, cancellationToken);

            eval.DataPoints["CreditLineAvailable"] = available.ToString("F2");
            eval.DataPoints["CreditLineLimit"] = limit.ToString("F2");

            if (limit == 0m)
            {
                eval.Status = LayerEvaluationStatus.Pass;
                eval.ReasonCode = "NO_CREDIT_LINE";
                eval.ReasonDescription = "No credit line configured — not applicable";
                eval.Severity = GovernanceSeverity.Info;
                return eval;
            }

            if (context.Amount > available)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "CREDIT_LINE_EXCEEDED";
                eval.ReasonDescription = $"Transaction amount {context.Amount:F2} exceeds available credit {available:F2} {context.Currency}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            var utilization = limit > 0 ? (limit - available + context.Amount) / limit : 0m;
            eval.DataPoints["CreditUtilization"] = utilization.ToString("F4");

            if (utilization > 0.9m)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "HIGH_CREDIT_UTILIZATION";
                eval.ReasonDescription = $"Credit line utilization {utilization:P2} above 90% warning threshold";
                eval.Severity = GovernanceSeverity.Medium;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "MONITOR_CREDIT_LINE",
                    Description = $"Credit line for {context.CounterpartyId} nearing exhaustion",
                    Severity = GovernanceSeverity.Medium,
                    ImposedByLayer = Name
                });
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "CREDIT_LINE_OK";
            eval.ReasonDescription = $"Credit line available ({available:F2} {context.Currency} remaining)";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Credit line check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "CREDIT_CHECK_DEGRADED";
            eval.ReasonDescription = $"Credit line provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
