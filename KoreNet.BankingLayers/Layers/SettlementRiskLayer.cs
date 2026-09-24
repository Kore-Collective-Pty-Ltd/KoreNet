using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 7: Settlement Risk — Evaluates settlement method risk and counterparty settlement reliability.
/// </summary>
public sealed class SettlementRiskLayer : IBankingLayer
{
    public string Name => "SettlementRisk";
    public int Order => 7;

    private readonly ISettlementRiskProvider _settlementRiskProvider;
    private readonly ILogger<SettlementRiskLayer> _logger;
    private const decimal HighRiskThreshold = 75m;
    private const decimal CriticalRiskThreshold = 90m;

    public SettlementRiskLayer(ISettlementRiskProvider settlementRiskProvider, ILogger<SettlementRiskLayer> logger)
    {
        _settlementRiskProvider = settlementRiskProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            var settlementMethod = context.SettlementMethod ?? "Gross";
            var riskScore = await _settlementRiskProvider.GetSettlementRiskScoreAsync(
                settlementMethod, context.Currency, context.Amount, cancellationToken);

            eval.DataPoints["SettlementMethod"] = settlementMethod;
            eval.DataPoints["SettlementRiskScore"] = riskScore.ToString("F2");

            if (riskScore >= CriticalRiskThreshold)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "CRITICAL_SETTLEMENT_RISK";
                eval.ReasonDescription = $"Settlement risk score {riskScore:F0} exceeds critical threshold {CriticalRiskThreshold}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            if (riskScore >= HighRiskThreshold)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "HIGH_SETTLEMENT_RISK";
                eval.ReasonDescription = $"Settlement risk score {riskScore:F0} exceeds high threshold {HighRiskThreshold}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            if (!string.IsNullOrEmpty(context.CorridorCode))
            {
                var isSupported = await _settlementRiskProvider.IsSettlementMethodSupportedAsync(
                    settlementMethod, context.CorridorCode, cancellationToken);
                if (!isSupported)
                {
                    eval.Status = LayerEvaluationStatus.Fail;
                    eval.ReasonCode = "UNSUPPORTED_SETTLEMENT_METHOD";
                    eval.ReasonDescription = $"Settlement method {settlementMethod} not supported for corridor {context.CorridorCode}";
                    eval.Severity = GovernanceSeverity.High;
                    eval.IsBlocking = true;
                    return eval;
                }
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "SETTLEMENT_RISK_OK";
            eval.ReasonDescription = $"Settlement risk score {riskScore:F0} within acceptable range";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Settlement risk check degraded for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Degraded;
            eval.ReasonCode = "SETTLEMENT_RISK_DEGRADED";
            eval.ReasonDescription = $"Settlement risk provider unavailable: {ex.Message}";
            eval.Severity = GovernanceSeverity.Medium;
        }

        return eval;
    }
}
