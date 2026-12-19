using System.Diagnostics;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.TransactionGate;

/// <summary>
/// Settlement release gate — performs final revalidation before irreversible operations
/// such as bank payment dispatch, blockchain broadcast, vault release, treasury transfer,
/// correspondent movement, external connector send, and final settlement adapter operations.
/// </summary>
public sealed class SettlementReleaseGate : ISettlementReleaseGate
{
    private readonly IEnumerable<IBankingLayer> _bankingLayers;
    private readonly IEnumerable<IOmegaLayer> _omegaLayers;
    private readonly IGovernanceAuditPersistence _auditPersistence;
    private readonly ILogger<SettlementReleaseGate> _logger;

    private static readonly ActivitySource ActivitySource = new("KoreNet.Governance.ReleaseGate");

    public SettlementReleaseGate(
        IEnumerable<IBankingLayer> bankingLayers,
        IEnumerable<IOmegaLayer> omegaLayers,
        IGovernanceAuditPersistence auditPersistence,
        ILogger<SettlementReleaseGate> logger)
    {
        _bankingLayers = bankingLayers;
        _omegaLayers = omegaLayers;
        _auditPersistence = auditPersistence;
        _logger = logger;
    }

    public async Task<GovernanceVerdict> RevalidateBeforeReleaseAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        using var activity = ActivitySource.StartActivity("SettlementReleaseRevalidation");
        activity?.SetTag("transaction.id", context.TransactionId);
        activity?.SetTag("correlation.id", context.CorrelationId);
        activity?.SetTag("revalidation", true);

        var sw = Stopwatch.StartNew();

        _logger.LogInformation(
            "Settlement release revalidation started for {TransactionId} ({CorrelationId})",
            context.TransactionId, context.CorrelationId);

        // Mark context as revalidation
        context.IsRevalidation = true;

        // Run critical banking layers for revalidation (subset focused on settlement finality)
        var criticalBankingLayers = _bankingLayers
            .Where(l => l.Name is "Liquidity" or "ReserveIntegrity" or "FinalSettlementIntegrity" or "ComplianceSanctions")
            .OrderBy(l => l.Order).ToArray();
        var omegaLayers = _omegaLayers.OrderBy(layer => layer.Order).ToArray();
        var registrationErrors = new[] { "Liquidity", "ReserveIntegrity", "FinalSettlementIntegrity", "ComplianceSanctions" }
            .Where(name => criticalBankingLayers.Count(layer => layer.Name == name) != 1)
            .Concat(new[] { "Reflexive", "SovereignFoundational", "Teleological" }
                .Where(name => omegaLayers.Count(layer => layer.Name == name) != 1))
            .Select(name => new LayerEvaluation
            {
                LayerName = name, Status = LayerEvaluationStatus.Error, IsBlocking = true,
                Severity = GovernanceSeverity.Critical, ReasonCode = "RELEASE_LAYER_REGISTRATION_INVALID",
                ReasonDescription = "Exactly one required layer registration must exist"
            }).ToArray();

        var bankingTasks = criticalBankingLayers
            .Select(async layer =>
            {
                try
                {
                    return ValidateLayerResult(await layer.EvaluateAsync(context, cancellationToken), layer.Name);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Release gate banking layer {Layer} failed for {TransactionId}", layer.Name, context.TransactionId);
                    return new LayerEvaluation
                    {
                        LayerName = layer.Name,
                        Order = layer.Order,
                        Status = LayerEvaluationStatus.Error,
                        ReasonCode = "RELEASE_LAYER_ERROR",
                        ReasonDescription = $"Release gate layer {layer.Name} error: {ex.Message}",
                        Severity = GovernanceSeverity.Critical,
                        IsBlocking = true
                    };
                }
            });

        var bankingResults = await Task.WhenAll(bankingTasks);

        // Run all omega layers for revalidation
        var omegaTasks = omegaLayers
            .Select(async layer =>
            {
                try
                {
                    return ValidateLayerResult(await layer.EvaluateAsync(context, cancellationToken), layer.Name);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Release gate omega layer {Layer} failed for {TransactionId}", layer.Name, context.TransactionId);
                    return new LayerEvaluation
                    {
                        LayerName = layer.Name,
                        Order = layer.Order,
                        Status = LayerEvaluationStatus.Error,
                        ReasonCode = "RELEASE_OMEGA_ERROR",
                        ReasonDescription = $"Release gate omega {layer.Name} error: {ex.Message}",
                        Severity = GovernanceSeverity.Critical,
                        IsBlocking = true
                    };
                }
            });

        var omegaResults = await Task.WhenAll(omegaTasks);

        sw.Stop();

        // Determine verdict
        var allResults = bankingResults.Concat(omegaResults).Concat(registrationErrors).ToArray();
        var hasBlocking = allResults.Any(r => r.IsBlocking);
        var hasSovereignViolation = allResults.Any(r => r.Severity == GovernanceSeverity.Sovereign);
        var hasCritical = allResults.Any(r => r.Severity == GovernanceSeverity.Critical);
        var hasConditional = allResults.Any(r => r.Status == LayerEvaluationStatus.ConditionalPass || r.Conditions.Count != 0);
        var conditions = allResults.SelectMany(r => r.Conditions).ToArray();

        GovernanceDecision decision;
        string reasonCode;
        string reasonDescription;
        GovernanceSeverity severity;

        if (hasSovereignViolation)
        {
            decision = GovernanceDecision.KillSwitch;
            reasonCode = "RELEASE_SOVEREIGN_VIOLATION";
            reasonDescription = "Sovereign invariant violation detected during release revalidation";
            severity = GovernanceSeverity.Sovereign;
        }
        else if (hasBlocking)
        {
            var blockingLayers = allResults.Where(r => r.IsBlocking).Select(r => r.LayerName).ToArray();
            decision = hasCritical ? GovernanceDecision.Reject : GovernanceDecision.Hold;
            reasonCode = "RELEASE_BLOCKED";
            reasonDescription = $"Release blocked by: {string.Join(", ", blockingLayers)}";
            severity = hasCritical ? GovernanceSeverity.Critical : GovernanceSeverity.High;
        }
        else if (hasConditional)
        {
            decision = GovernanceDecision.Hold;
            reasonCode = "RELEASE_CONDITIONAL";
            reasonDescription = "Release held pending satisfaction of conditions";
            severity = GovernanceSeverity.Medium;
        }
        else
        {
            decision = GovernanceDecision.Allow;
            reasonCode = "RELEASE_APPROVED";
            reasonDescription = "Release revalidation passed — all checks clear";
            severity = GovernanceSeverity.Info;
        }

        var verdict = new GovernanceVerdict
        {
            EvaluationId = Guid.NewGuid().ToString("N"),
            Allowed = decision == GovernanceDecision.Allow,
            Decision = decision,
            ReasonCode = reasonCode,
            ReasonDescription = reasonDescription,
            Severity = severity,
            BankingLayerResults = bankingResults.Concat(registrationErrors).ToList(),
            OmegaLayerResults = omegaResults.ToList(),
            Conditions = conditions.ToList(),
            CorrelationId = context.CorrelationId,
            TransactionId = context.TransactionId,
            EvaluatedAtUtc = DateTimeOffset.UtcNow,
            EvaluatedBy = "KoreNet.SettlementReleaseGate",
            EvaluationDurationMs = sw.Elapsed.TotalMilliseconds,
            IsRevalidation = true
        };

        verdict.PayloadHash = ComputePayloadHash(verdict);

        // TRUTH CONTROL: an Allow verdict is an internal "release" outcome
        // advancing the transaction toward irreversible execution. Under the
        // settlement-truth contract it requires a durable internal-outcome
        // decision; absent, conflicting or ambiguous authority fails closed —
        // the verdict is downgraded to Reject before the audit record is
        // persisted, so the release can never proceed on a bare layer pass.
        if (verdict.Allowed)
        {
            var truthVerdict = await TransactionGateTruthGuards.AuthorizeReleaseAsync(
                context.TransactionId, context.CorrelationId,
                ComputeDecisionEvidenceRef(verdict), cancellationToken);

            if (!truthVerdict.Allowed)
            {
                var reconciliation = await TransactionGateTruthGuards
                    .ResolveReleaseReconciliationAsync(
                        context.TransactionId, context.CorrelationId, cancellationToken);
                _logger.LogWarning(
                    "Settlement release truth guard denied {TransactionId}: {Code} — {Detail} (reconciliation: {State}, {ReconciliationDetail})",
                    context.TransactionId, truthVerdict.Code, truthVerdict.Detail,
                    reconciliation.State, reconciliation.Detail);

                verdict.Decision = GovernanceDecision.Reject;
                verdict.Allowed = false;
                verdict.ReasonCode = $"TRUTH_GUARD_{truthVerdict.Code}";
                verdict.ReasonDescription =
                    $"Release blocked by settlement-truth guard: {truthVerdict.Detail} " +
                    $"(reconciliation: {reconciliation.State})";
                verdict.PayloadHash = ComputePayloadHash(verdict);
            }
        }

        // Persist audit record
        try
        {
            var auditRecord = CreateAuditRecord(verdict, context);
            await _auditPersistence.PersistAuditRecordAsync(auditRecord, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to persist release gate audit record for {TransactionId}", context.TransactionId);
            throw;
        }

        activity?.SetTag("governance.decision", decision.ToString());
        activity?.SetTag("governance.allowed", verdict.Allowed);

        _logger.LogInformation(
            "Settlement release revalidation completed for {TransactionId}: {Decision} ({ReasonCode}) in {DurationMs:F1}ms",
            context.TransactionId, decision, reasonCode, sw.Elapsed.TotalMilliseconds);

        return verdict;
    }

    private static LayerEvaluation ValidateLayerResult(LayerEvaluation? result, string layerName)
    {
        if (result is null || result.LayerName != layerName || result.Conditions is null)
            throw new InvalidOperationException("Release layer returned an invalid evaluation");
        if (result.Status is not (LayerEvaluationStatus.Pass or LayerEvaluationStatus.PassWithWarnings
            or LayerEvaluationStatus.ConditionalPass))
            result.IsBlocking = true;
        return result;
    }

    private static string ComputePayloadHash(GovernanceVerdict verdict)
    {
        var payload = verdict.GetSignablePayload();
        var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(payload));
        return Convert.ToHexStringLower(hash);
    }

    /// <summary>
    /// Stable evidence ref for the truth-guard decision ledger. PayloadHash
    /// carries EvaluationId/EvaluatedAtUtc — a fresh value every call — so a
    /// revalidation of an unchanged payment never replays as identical and
    /// instead fails closed as AUTHORITY_CONFLICTING, soft-bricking retried
    /// dispatches. The decision evidence hashes only decision-relevant
    /// content: an unchanged re-evaluation replays idempotently; a
    /// materially different verdict still conflicts, fail-closed.
    /// </summary>
    private static string ComputeDecisionEvidenceRef(GovernanceVerdict verdict)
    {
        var shape = string.Join("|",
            new[] { verdict.TransactionId, verdict.Decision.ToString(), verdict.ReasonCode }
                .Concat(verdict.BankingLayerResults.Select(r =>
                    $"{r.LayerName}:{r.Status}:{r.IsBlocking}:{r.Severity}:{r.Conditions?.Count ?? 0}"))
                .Concat(verdict.OmegaLayerResults.Select(r =>
                    $"{r.LayerName}:{r.Status}:{r.IsBlocking}:{r.Severity}:{r.Conditions?.Count ?? 0}"))
                .Append($"conditions:{verdict.Conditions?.Count ?? 0}"));
        var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(shape));
        return Convert.ToHexStringLower(hash);
    }

    private static GovernanceAuditRecord CreateAuditRecord(GovernanceVerdict verdict, TransactionContext context)
    {
        return new GovernanceAuditRecord
        {
            EvaluationId = verdict.EvaluationId,
            TransactionId = verdict.TransactionId,
            CorrelationId = verdict.CorrelationId,
            OperationType = context.OperationType,
            Decision = verdict.Decision,
            Allowed = verdict.Allowed,
            ReasonCode = verdict.ReasonCode,
            Severity = verdict.Severity,
            BankingLayerResultsJson = System.Text.Json.JsonSerializer.Serialize(verdict.BankingLayerResults),
            OmegaLayerResultsJson = System.Text.Json.JsonSerializer.Serialize(verdict.OmegaLayerResults),
            ConditionsJson = System.Text.Json.JsonSerializer.Serialize(verdict.Conditions),
            TransactionContextJson = System.Text.Json.JsonSerializer.Serialize(context),
            PayloadHash = verdict.PayloadHash,
            MerkleRoot = verdict.MerkleRoot,
            EvaluationDurationMs = verdict.EvaluationDurationMs,
            Currency = context.Currency,
            Amount = context.Amount,
            IsRevalidation = verdict.IsRevalidation,
            ActorUserId = context.ActorUserId,
            ActorServiceId = context.ActorServiceId,
            EvaluatedBy = verdict.EvaluatedBy,
            EvaluatedAtUtc = verdict.EvaluatedAtUtc
        };
    }
}
