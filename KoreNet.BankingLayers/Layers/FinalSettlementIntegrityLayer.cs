using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.BankingLayers.Layers;

/// <summary>
/// Banking Layer 12: Final Settlement Integrity — Verifies settlement finality conditions
/// including duplicate detection, state consistency, and settlement adapter readiness.
/// </summary>
public sealed class FinalSettlementIntegrityLayer : IBankingLayer
{
    public string Name => "FinalSettlementIntegrity";
    public int Order => 12;

    private readonly ILedgerIntegrityProvider _ledgerProvider;
    private readonly ISettlementRiskProvider _settlementRiskProvider;
    private readonly ILogger<FinalSettlementIntegrityLayer> _logger;

    public FinalSettlementIntegrityLayer(
        ILedgerIntegrityProvider ledgerProvider,
        ISettlementRiskProvider settlementRiskProvider,
        ILogger<FinalSettlementIntegrityLayer> logger)
    {
        _ledgerProvider = ledgerProvider;
        _settlementRiskProvider = settlementRiskProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };

        try
        {
            // Check for duplicate settlement attempts
            var isDuplicate = await _ledgerProvider.HasDuplicateSettlementAttemptAsync(
                context.TransactionId, context.Uetr, cancellationToken);

            if (isDuplicate)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "DUPLICATE_SETTLEMENT";
                eval.ReasonDescription = $"Duplicate settlement attempt detected for {context.TransactionId}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Check settlement state consistency
            var isConsistent = await _ledgerProvider.IsSettlementStateConsistentAsync(
                context.TransactionId, cancellationToken);

            if (!isConsistent)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "INCONSISTENT_SETTLEMENT_STATE";
                eval.ReasonDescription = $"Settlement state inconsistency detected for {context.TransactionId}";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            // Check for re-entrant execution
            var isReentrant = await _ledgerProvider.IsReentrantExecutionAsync(
                context.TransactionId, context.IdempotencyKey, cancellationToken);

            if (isReentrant)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "REENTRANT_EXECUTION";
                eval.ReasonDescription = $"Re-entrant execution detected for {context.TransactionId} with key {context.IdempotencyKey}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Check final settlement integrity score
            var integrityScore = await _settlementRiskProvider.GetFinalSettlementIntegrityScoreAsync(
                context.TransactionId, cancellationToken);
            eval.DataPoints["FinalIntegrityScore"] = integrityScore.ToString("F2");

            if (integrityScore < 50m)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "LOW_SETTLEMENT_INTEGRITY";
                eval.ReasonDescription = $"Final settlement integrity score {integrityScore:F0} below threshold";
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "SETTLEMENT_INTEGRITY_OK";
            eval.ReasonDescription = $"Settlement integrity verified (score: {integrityScore:F0})";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            // Settlement integrity failure is BLOCKING — fail closed (consistent with ComplianceSanctions)
            _logger.LogError(ex, "Final settlement integrity check FAILED for {TransactionId} — failing closed", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Fail;
            eval.ReasonCode = "SETTLEMENT_INTEGRITY_CHECK_FAILED";
            eval.ReasonDescription = $"Settlement integrity provider unavailable — failing closed: {ex.Message}";
            eval.Severity = GovernanceSeverity.Critical;
            eval.IsBlocking = true;
        }

        return eval;
    }
}
