using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging;

namespace KoreNet.OmegaEngine.Layers;

/// <summary>
/// Omega Layer 1: Reflexive — Detects internal consistency violations including
/// ledger coherence, state coherence, duplicate/double movement, correlation loop
/// anomalies, contradictory state, re-entrant execution risks, and inconsistent release status.
/// </summary>
public sealed class ReflexiveOmegaLayer : IOmegaLayer
{
    public string Name => "Reflexive";
    public int Order => 1;

    private readonly ILedgerIntegrityProvider _ledgerProvider;
    private readonly ILogger<ReflexiveOmegaLayer> _logger;

    public ReflexiveOmegaLayer(ILedgerIntegrityProvider ledgerProvider, ILogger<ReflexiveOmegaLayer> logger)
    {
        _ledgerProvider = ledgerProvider;
        _logger = logger;
    }

    public async Task<LayerEvaluation> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        var eval = new LayerEvaluation { LayerName = Name, Order = Order };
        var issues = new List<string>();

        try
        {
            // Ledger coherence check
            var sourceLedgerId = context.SourceLedgerId ?? context.SourceVaultId ?? "default";
            var isCoherent = await _ledgerProvider.IsLedgerCoherentAsync(sourceLedgerId, cancellationToken);
            eval.DataPoints["LedgerCoherent"] = isCoherent.ToString();

            if (!isCoherent)
            {
                issues.Add($"Ledger {sourceLedgerId} coherence violation detected");
            }

            // Duplicate/double movement detection
            var isDuplicate = await _ledgerProvider.HasDuplicateSettlementAttemptAsync(
                context.TransactionId, context.Uetr, cancellationToken);
            eval.DataPoints["DuplicateDetected"] = isDuplicate.ToString();

            if (isDuplicate)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "REFLEXIVE_DOUBLE_MOVEMENT";
                eval.ReasonDescription = $"Double movement detected for transaction {context.TransactionId}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Contradictory state detection
            var hasContradictory = await _ledgerProvider.HasContradictoryStateAsync(
                context.TransactionId, cancellationToken);
            eval.DataPoints["ContradictoryState"] = hasContradictory.ToString();

            if (hasContradictory)
            {
                issues.Add($"Contradictory state detected for transaction {context.TransactionId}");
            }

            // Re-entrant execution risk
            var isReentrant = await _ledgerProvider.IsReentrantExecutionAsync(
                context.TransactionId, context.IdempotencyKey, cancellationToken);
            eval.DataPoints["ReentrantRisk"] = isReentrant.ToString();

            if (isReentrant)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "REFLEXIVE_REENTRANT";
                eval.ReasonDescription = $"Re-entrant execution detected for {context.TransactionId}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            // Inconsistent release status
            var settlementStatus = await _ledgerProvider.GetSettlementStatusAsync(
                context.TransactionId, cancellationToken);
            eval.DataPoints["SettlementStatus"] = settlementStatus;

            if (settlementStatus == "RELEASED" && !context.IsRevalidation)
            {
                issues.Add("Settlement already released but not in revalidation mode");
            }

            // Correlation loop anomaly — check metadata for loop indicators
            if (context.Metadata.TryGetValue("CorrelationChainDepth", out var depthStr) &&
                int.TryParse(depthStr, out var depth) && depth > 5)
            {
                issues.Add($"Correlation chain depth {depth} exceeds safe threshold of 5");
            }

            // Aggregate findings
            if (issues.Count >= 3)
            {
                eval.Status = LayerEvaluationStatus.HardReject;
                eval.ReasonCode = "REFLEXIVE_MULTI_ANOMALY";
                eval.ReasonDescription = $"Multiple reflexive anomalies ({issues.Count}): {string.Join("; ", issues)}";
                eval.Severity = GovernanceSeverity.Critical;
                eval.IsBlocking = true;
                return eval;
            }

            if (issues.Count > 0)
            {
                eval.Status = LayerEvaluationStatus.Fail;
                eval.ReasonCode = "REFLEXIVE_ANOMALY";
                eval.ReasonDescription = string.Join("; ", issues);
                eval.Severity = GovernanceSeverity.High;
                eval.IsBlocking = true;
                return eval;
            }

            eval.Status = LayerEvaluationStatus.Pass;
            eval.ReasonCode = "REFLEXIVE_OK";
            eval.ReasonDescription = "All reflexive consistency checks passed";
            eval.Severity = GovernanceSeverity.Info;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reflexive omega layer error for {TransactionId}", context.TransactionId);
            eval.Status = LayerEvaluationStatus.Error;
            eval.ReasonCode = "REFLEXIVE_ERROR";
            eval.ReasonDescription = $"Reflexive check error: {ex.Message}";
            eval.Severity = GovernanceSeverity.High;
            eval.IsBlocking = true;
        }

        return eval;
    }
}
