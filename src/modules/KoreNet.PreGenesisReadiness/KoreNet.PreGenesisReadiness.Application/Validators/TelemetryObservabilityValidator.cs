using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 20 — Observability Readiness.
/// Validates telemetry and auditability.
/// </summary>
public sealed class TelemetryObservabilityValidator : IReadinessValidator
{
    private readonly ILogger<TelemetryObservabilityValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.TelemetryObservability;
    public int Order => 20;

    public TelemetryObservabilityValidator(ILogger<TelemetryObservabilityValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing telemetry/observability readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>
        {
            DataBackedCheck.NotYetImplemented(
                "app_insights_tracing_active", "Observability/AppInsights",
                "Application Insights tracing active", true),

            DataBackedCheck.NotYetImplemented(
                "distributed_traces_linked", "Observability/DistributedTracing",
                "Distributed traces linked across API / bus / worker / DB", true),

            DataBackedCheck.NotYetImplemented(
                "audit_events_flowing", "Observability/AuditEvents",
                "Audit events flowing", true),

            DataBackedCheck.NotYetImplemented(
                "structured_logs_emitted", "Observability/StructuredLogs",
                "Structured logs emitted", true),

            DataBackedCheck.NotYetImplemented(
                "readiness_failures_logged", "Observability/ReadinessLogs",
                "Readiness failures logged", true),

            DataBackedCheck.NotYetImplemented(
                "dashboard_data_sources_healthy", "Observability/Dashboards",
                "Dashboard data sources healthy", false),

            DataBackedCheck.NotYetImplemented(
                "alert_rules_configured", "Observability/Alerts",
                "Alert rules configured for critical failures", false),

            DataBackedCheck.NotYetImplemented(
                "correlation_ids_queryable", "Observability/CorrelationIds",
                "Correlation IDs queryable", true),

            DataBackedCheck.NotYetImplemented(
                "exception_aggregation_working", "Observability/Exceptions",
                "Exception aggregation working", false)
        };

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Telemetry/observability readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
