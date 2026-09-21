using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 18 — Worker / Orchestration Readiness.
/// Validates background workers.
/// </summary>
public sealed class BackgroundWorkerReadinessValidator : IReadinessValidator
{
    private readonly ILogger<BackgroundWorkerReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.BackgroundWorkerReadiness;
    public int Order => 16;

    private static readonly string[] RequiredWorkers =
    {
        "onboarding_progression",
        "compliance_orchestration",
        "account_issuance_polling",
        "account_number_retrieval_retry",
        "corridor_readiness_validator",
        "vault_account_pairing_validator",
        "reconciliation_kickoff_worker",
        "toggle_dependency_enforcer",
        "stale_workflow_detector",
        "readiness_report_generator"
    };

    public BackgroundWorkerReadinessValidator(ILogger<BackgroundWorkerReadinessValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing background worker readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var worker in RequiredWorkers)
        {
            var entity = $"Worker/{worker}";

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"worker_registered_{worker}", entity,
                $"Worker registered: {worker}", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"worker_healthy_{worker}", entity,
                $"Worker healthy: {worker}", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"queue_bindings_correct_{worker}", entity,
                $"Queue bindings correct for {worker}", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"retries_configured_{worker}", entity,
                $"Retries configured for {worker}", false));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"dlq_policy_configured_{worker}", entity,
                $"DLQ policy configured for {worker}", false));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"idempotency_present_{worker}", entity,
                $"Idempotency present for {worker}", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"telemetry_present_{worker}", entity,
                $"Telemetry present for {worker}", false));
        }

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Background worker readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
