using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Governance.Engines;

/// <summary>
/// Composite governance engine that runs all 12 banking layers and 3 omega layers,
/// aggregates results, determines the final verdict, creates audit records,
/// and emits telemetry. This is the authoritative governance evaluator.
/// </summary>
public sealed class CompositeGovernanceEngine : ITransactionGovernanceEngine
{
    private readonly IEnumerable<IBankingLayer> _bankingLayers;
    private readonly IEnumerable<IOmegaLayer> _omegaLayers;
    private readonly IGovernanceAuditPersistence _auditPersistence;
    private readonly ILogger<CompositeGovernanceEngine> _logger;
    private static readonly ActivitySource ActivitySource = new("KoreNet.Governance");

    public CompositeGovernanceEngine(
        IEnumerable<IBankingLayer> bankingLayers,
        IEnumerable<IOmegaLayer> omegaLayers,
        IGovernanceAuditPersistence auditPersistence,
        ILogger<CompositeGovernanceEngine> logger)
    {
        _bankingLayers = bankingLayers ?? throw new ArgumentNullException(nameof(bankingLayers));
        _omegaLayers = omegaLayers ?? throw new ArgumentNullException(nameof(omegaLayers));
        _auditPersistence = auditPersistence ?? throw new ArgumentNullException(nameof(auditPersistence));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public async Task<GovernanceVerdict> EvaluateAsync(TransactionContext context, CancellationToken cancellationToken = default)
    {
        using var activity = ActivitySource.StartActivity("GovernanceEvaluation");
        activity?.SetTag("transaction.id", context.TransactionId);
        activity?.SetTag("correlation.id", context.CorrelationId);
        activity?.SetTag("operation.type", context.OperationType);

        var sw = Stopwatch.StartNew();
        var evaluationId = Guid.NewGuid().ToString("N");

        _logger.LogInformation(
            "Starting governance evaluation {EvaluationId} for transaction {TransactionId} ({OperationType}, {Amount} {Currency})",
            evaluationId, context.TransactionId, context.OperationType, context.Amount, context.Currency);

        // Run banking layers — parallelise where safe (all are independent reads)
        var bankingResults = await EvaluateBankingLayersAsync(context, cancellationToken);

        // Run omega layers — parallelise where safe
        var omegaResults = await EvaluateOmegaLayersAsync(context, cancellationToken);

        sw.Stop();

        // Aggregate into final verdict
        var verdict = AggregateVerdict(evaluationId, context, bankingResults, omegaResults, sw.Elapsed.TotalMilliseconds);

        // Compute payload hash
        verdict.PayloadHash = ComputePayloadHash(verdict);
        verdict.EvaluatedBy = Environment.MachineName;

        // Persist audit record
        await PersistAuditAsync(verdict, context, cancellationToken);

        activity?.SetTag("governance.decision", verdict.Decision.ToString());
        activity?.SetTag("governance.allowed", verdict.Allowed);
        activity?.SetTag("governance.duration_ms", verdict.EvaluationDurationMs);

        _logger.LogInformation(
            "Governance evaluation {EvaluationId} completed: {Decision} (Allowed={Allowed}) in {DurationMs:F1}ms for transaction {TransactionId}",
            evaluationId, verdict.Decision, verdict.Allowed, verdict.EvaluationDurationMs, context.TransactionId);

        return verdict;
    }

    private async Task<List<LayerEvaluation>> EvaluateBankingLayersAsync(TransactionContext context, CancellationToken ct)
    {
        var orderedLayers = _bankingLayers.OrderBy(l => l.Order).ToList();
        var tasks = orderedLayers.Select(async layer =>
        {
            var layerSw = Stopwatch.StartNew();
            try
            {
                var result = await layer.EvaluateAsync(context, ct);
                layerSw.Stop();
                result.DurationMs = layerSw.Elapsed.TotalMilliseconds;
                result.LayerType = "Banking";
                return result;
            }
            catch (Exception ex)
            {
                layerSw.Stop();
                _logger.LogError(ex, "Banking layer {LayerName} failed for transaction {TransactionId}", layer.Name, context.TransactionId);
                return new LayerEvaluation
                {
                    LayerName = layer.Name,
                    Order = layer.Order,
                    LayerType = "Banking",
                    Status = LayerEvaluationStatus.Error,
                    ReasonCode = "LAYER_ERROR",
                    ReasonDescription = $"Banking layer {layer.Name} encountered an error: {ex.Message}",
                    Severity = GovernanceSeverity.High,
                    IsBlocking = true,
                    DurationMs = layerSw.Elapsed.TotalMilliseconds
                };
            }
        });

        var results = await Task.WhenAll(tasks);
        return results.OrderBy(r => r.Order).ToList();
    }

    private async Task<List<LayerEvaluation>> EvaluateOmegaLayersAsync(TransactionContext context, CancellationToken ct)
    {
        var orderedLayers = _omegaLayers.OrderBy(l => l.Order).ToList();
        var tasks = orderedLayers.Select(async layer =>
        {
            var layerSw = Stopwatch.StartNew();
            try
            {
                var result = await layer.EvaluateAsync(context, ct);
                layerSw.Stop();
                result.DurationMs = layerSw.Elapsed.TotalMilliseconds;
                result.LayerType = "Omega";
                return result;
            }
            catch (Exception ex)
            {
                layerSw.Stop();
                _logger.LogError(ex, "Omega layer {LayerName} failed for transaction {TransactionId}", layer.Name, context.TransactionId);
                return new LayerEvaluation
                {
                    LayerName = layer.Name,
                    Order = layer.Order,
                    LayerType = "Omega",
                    Status = LayerEvaluationStatus.Error,
                    ReasonCode = "LAYER_ERROR",
                    ReasonDescription = $"Omega layer {layer.Name} encountered an error: {ex.Message}",
                    Severity = GovernanceSeverity.Critical,
                    IsBlocking = true,
                    DurationMs = layerSw.Elapsed.TotalMilliseconds
                };
            }
        });

        var results = await Task.WhenAll(tasks);
        return results.OrderBy(r => r.Order).ToList();
    }

    private GovernanceVerdict AggregateVerdict(
        string evaluationId,
        TransactionContext context,
        List<LayerEvaluation> bankingResults,
        List<LayerEvaluation> omegaResults,
        double totalDurationMs)
    {
        var allResults = bankingResults.Concat(omegaResults).ToList();
        var conditions = allResults.SelectMany(r => r.Conditions).ToList();

        // Decision logic — sovereign invariant failures are non-negotiable
        var sovereignFailure = omegaResults
            .FirstOrDefault(r => r.LayerName == "SovereignFoundational" &&
                (r.Status == LayerEvaluationStatus.HardReject || r.Severity == GovernanceSeverity.Sovereign));

        if (sovereignFailure != null)
        {
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.KillSwitch, false, sovereignFailure.ReasonCode, sovereignFailure.ReasonDescription, GovernanceSeverity.Sovereign);
        }

        // Sanctions / prohibited corridor => Reject
        var sanctionsFailure = allResults
            .FirstOrDefault(r => r.LayerName == "ComplianceSanctions" && r.Status == LayerEvaluationStatus.HardReject);
        if (sanctionsFailure != null)
        {
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.Reject, false, sanctionsFailure.ReasonCode, sanctionsFailure.ReasonDescription, GovernanceSeverity.Critical);
        }

        // Check for any hard rejects
        var hardRejects = allResults.Where(r => r.Status == LayerEvaluationStatus.HardReject).ToList();
        if (hardRejects.Count > 0)
        {
            var worst = hardRejects.OrderByDescending(r => r.Severity).First();
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.Reject, false, worst.ReasonCode, worst.ReasonDescription, worst.Severity);
        }

        // Check for critical errors
        var criticalErrors = allResults.Where(r => r.Status == LayerEvaluationStatus.Error && r.Severity >= GovernanceSeverity.Critical).ToList();
        if (criticalErrors.Count > 0)
        {
            var worst = criticalErrors.OrderByDescending(r => r.Severity).First();
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.Escalate, false, "CRITICAL_LAYER_ERROR", $"Critical error in layer {worst.LayerName}", GovernanceSeverity.Critical);
        }

        // Systemic multi-layer threat => Escalate or KillSwitch
        var failingLayers = allResults.Where(r => r.IsBlocking || r.Status == LayerEvaluationStatus.Fail).ToList();
        if (failingLayers.Count >= 3)
        {
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.Escalate, false, "SYSTEMIC_MULTI_LAYER_THREAT",
                $"Multiple layers failing ({failingLayers.Count}): {string.Join(", ", failingLayers.Select(f => f.LayerName))}",
                GovernanceSeverity.Critical);
        }

        // Material failures => Hold or Reject
        if (failingLayers.Count > 0)
        {
            var worst = failingLayers.OrderByDescending(r => r.Severity).First();
            var decision = worst.Severity >= GovernanceSeverity.High ? GovernanceDecision.Reject : GovernanceDecision.Hold;
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                decision, false, worst.ReasonCode, worst.ReasonDescription, worst.Severity);
        }

        // Conditional issues
        var conditionalResults = allResults.Where(r => r.Status == LayerEvaluationStatus.ConditionalPass).ToList();
        if (conditionalResults.Count > 0 || conditions.Count > 0)
        {
            var maxSeverity = conditionalResults.Count > 0 ? conditionalResults.Max(c => c.Severity) : GovernanceSeverity.Medium;
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.AllowWithConditions, true, "CONDITIONAL_PASS",
                $"Conditions from: {string.Join(", ", conditionalResults.Select(c => c.LayerName))}",
                maxSeverity);
        }

        // Non-critical errors with degraded data => Allow with warning
        var degradedResults = allResults.Where(r => r.Status == LayerEvaluationStatus.Degraded || r.Status == LayerEvaluationStatus.Error).ToList();
        if (degradedResults.Count > 0)
        {
            return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
                GovernanceDecision.AllowWithConditions, true, "DEGRADED_DATA",
                $"Degraded data from: {string.Join(", ", degradedResults.Select(d => d.LayerName))}",
                GovernanceSeverity.Medium);
        }

        // All clear
        return BuildVerdict(evaluationId, context, bankingResults, omegaResults, conditions, totalDurationMs,
            GovernanceDecision.Allow, true, "ALL_LAYERS_PASS", "All governance layers passed evaluation", GovernanceSeverity.Info);
    }

    private static GovernanceVerdict BuildVerdict(
        string evaluationId,
        TransactionContext context,
        List<LayerEvaluation> bankingResults,
        List<LayerEvaluation> omegaResults,
        List<GovernanceCondition> conditions,
        double durationMs,
        GovernanceDecision decision,
        bool allowed,
        string reasonCode,
        string reasonDescription,
        GovernanceSeverity severity)
    {
        return new GovernanceVerdict
        {
            EvaluationId = evaluationId,
            Allowed = allowed,
            Decision = decision,
            ReasonCode = reasonCode,
            ReasonDescription = reasonDescription,
            Severity = severity,
            BankingLayerResults = bankingResults,
            OmegaLayerResults = omegaResults,
            Conditions = conditions,
            CorrelationId = context.CorrelationId,
            TransactionId = context.TransactionId,
            EvaluationDurationMs = durationMs,
            IsRevalidation = context.IsRevalidation,
            EvaluatedAtUtc = DateTimeOffset.UtcNow
        };
    }

    private static string ComputePayloadHash(GovernanceVerdict verdict)
    {
        var payload = verdict.GetSignablePayload();
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        return Convert.ToHexStringLower(hashBytes);
    }

    private async Task PersistAuditAsync(GovernanceVerdict verdict, TransactionContext context, CancellationToken ct)
    {
        try
        {
            var record = new GovernanceAuditRecord
            {
                EvaluationId = verdict.EvaluationId,
                TransactionId = verdict.TransactionId,
                CorrelationId = verdict.CorrelationId,
                OperationType = context.OperationType,
                Decision = verdict.Decision,
                Allowed = verdict.Allowed,
                ReasonCode = verdict.ReasonCode,
                Severity = verdict.Severity,
                BankingLayerResultsJson = JsonSerializer.Serialize(verdict.BankingLayerResults),
                OmegaLayerResultsJson = JsonSerializer.Serialize(verdict.OmegaLayerResults),
                ConditionsJson = JsonSerializer.Serialize(verdict.Conditions),
                TransactionContextJson = JsonSerializer.Serialize(context),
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

            await _auditPersistence.PersistAuditRecordAsync(record, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to persist governance audit record for evaluation {EvaluationId}", verdict.EvaluationId);
            // Do not throw — audit persistence failure should not block the verdict
            // but must be logged and monitored
        }
    }
}
