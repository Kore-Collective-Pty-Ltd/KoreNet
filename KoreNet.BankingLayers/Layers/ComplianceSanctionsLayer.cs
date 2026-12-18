using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 5: Compliance &amp; Sanctions — Screens counterparties, corridors, and jurisdictions
/// against sanctions lists. Hard reject on match. No degraded pass allowed.
/// </summary>
public sealed class ComplianceSanctionsLayer : IBankingLayer
{
    public string Name => "ComplianceSanctions";
    public int Order => 5;

    private readonly ISanctionsComplianceProvider _sanctionsProvider;
    private readonly ICorridorPolicyProvider _corridorProvider;
    private readonly ILogger<ComplianceSanctionsLayer> _logger;

    public ComplianceSanctionsLayer(
        ISanctionsComplianceProvider sanctionsProvider,
        ICorridorPolicyProvider corridorProvider,
        ILogger<ComplianceSanctionsLayer> logger)
    {
        _sanctionsProvider = sanctionsProvider;
        _corridorProvider = corridorProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            // Sanctions screening — counterparty
            var isSanctioned = await _sanctionsProvider.IsCounterpartySanctionedAsync(
                context.CounterpartyId, context.CounterpartyBic, context.CounterpartyCountry, cancellationToken);

            if (isSanctioned)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "SANCTIONED_COUNTERPARTY";
                eval.ReasonDescription = $"Counterparty {context.CounterpartyId ?? context.CounterpartyBic ?? "unknown"} is sanctioned";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Prohibited corridor check
            if (!string.IsNullOrEmpty(context.CorridorCode))
            {
                var isProhibited = await _sanctionsProvider.IsCorridorProhibitedAsync(context.CorridorCode, cancellationToken);
                if (isProhibited)
                {
                    eval.Status = LayerEvaluationStatus.HardReject;
                    eval.ReasonCode = "PROHIBITED_CORRIDOR";
                    eval.ReasonDescription = $"Corridor {context.CorridorCode} is prohibited by sanctions regulations";
                    eval.Severity = GovernanceSeverity.Critical;
                    eval.IsBlocking = true;
                    return eval;
                }
            }

            // Watchlist check
            var isOnWatchlist = await _sanctionsProvider.IsOnWatchlistAsync(context.CounterpartyId, context.CounterpartyName, cancellationToken);
            if (isOnWatchlist)
            {
                eval.Status = LayerEvaluationStatus.ConditionalPass;
                eval.ReasonCode = "WATCHLIST_MATCH";
                eval.ReasonDescription = $"Counterparty matches watchlist — enhanced due diligence required";
                eval.Severity = GovernanceSeverity.High;
                eval.Conditions.Add(new GovernanceCondition
                {
                    ConditionCode = "ENHANCED_DUE_DILIGENCE",
                    Description = "Counterparty on watchlist — EDD required before settlement",
                    Severity = GovernanceSeverity.High,
                    ImposedByLayer = Name,
                    IsMandatory = true
                });
                return eval;
            }

            // AML risk score check
            var amlScore = context.AmlRiskScore ?? await _sanctionsProvider.GetAmlRiskScoreAsync(context.CounterpartyId, context.KoreId, cancellationToken);
            eval.DataPoints["AmlRiskScore"] = amlScore.ToString("F2");

            if (amlScore > 80m)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "HIGH_AML_RISK";
                eval.ReasonDescription = $"AML risk score {amlScore:F0} exceeds threshold of 80";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "COMPLIANCE_CLEAR";
            eval.ReasonDescription = "Sanctions and compliance screening passed";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            // Compliance screening failure is BLOCKING — fail closed
            _logger.LogError(ex, "Compliance sanctions check FAILED for {TransactionId} — failing closed", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Fail;
            eval.ReasonCode = "COMPLIANCE_CHECK_FAILED";
            eval.ReasonDescription = $"Compliance screening unavailable — failing closed: {ex.Message}";
            eval.Severity = GovernanceSeverity.Critical;
            eval.IsBlocking = true;
        }

        return eval;
    }
}
