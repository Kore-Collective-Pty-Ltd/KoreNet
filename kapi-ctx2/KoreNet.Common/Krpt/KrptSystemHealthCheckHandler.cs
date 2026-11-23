using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptHealthCheckAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status);

public interface IKrptHealthCheckAuditSink
{
    Task PublishAsync(KrptHealthCheckAudit audit, CancellationToken ct);
}

public sealed class KrptSystemHealthCheckHandler(
    HealthCheckService healthChecks,
    IKrptHealthCheckAuditSink auditSink,
    ILogger<KrptSystemHealthCheckHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.HEALTHCHECK";
    public string TriggerId => Id;

    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        HandleSelectedAsync(envelope, Id, "krpt.healthcheck", "host", null, false, ct);

    internal async Task<KrptDispatchResult> HandleSelectedAsync(
        KrptEnvelope envelope, string triggerId, string eventPrefix, string scope,
        Func<HealthCheckRegistration, bool>? predicate, bool allowEmpty, CancellationToken ct,
        bool requireDegraded = false)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (envelope.TriggerId != triggerId || envelope.Domain != "SYSTEM" ||
            string.IsNullOrWhiteSpace(envelope.CorrelationId) || string.IsNullOrWhiteSpace(envelope.KrptId))
            throw new ArgumentException("Invalid system health-check envelope.", nameof(envelope));

        // Caller-supplied policy metadata must match this trigger's canonical contract; probing on a
        // downgraded risk or authorisation would record the observation under the wrong classification.
        if (envelope.Kind != (requireDegraded ? KrptKind.Alert : KrptKind.Event) ||
            envelope.Risk != (requireDegraded ? KrptRisk.Medium : KrptRisk.Low) ||
            envelope.Authorization != KrptAuthorization.Service ||
            envelope.Boundary != KrptBoundary.InternalTruth ||
            envelope.Version != "1.0.0" ||
            envelope.AuditClassification != "OPERATIONAL" || envelope.DataClassification != "INTERNAL")
            throw new ArgumentException("Invalid system health-check envelope.", nameof(envelope));

        ct.ThrowIfCancellationRequested();
        try
        {
            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            {
                await EmitAsync(envelope, $"{eventPrefix}.refused", "UNSUPPORTED_MODE", ct);
                ct.ThrowIfCancellationRequested();
                return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                    envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                    "System health checks require Validate mode; no state-changing mode is supported.");
            }

            await EmitAsync(envelope, $"{eventPrefix}.started", "CHECKING", ct);
            ct.ThrowIfCancellationRequested();
            HealthReport report;
            try
            {
                report = await healthChecks.CheckHealthAsync(predicate, ct).WaitAsync(ct);
                ct.ThrowIfCancellationRequested();
                if (!allowEmpty && report.Entries.Count == 0)
                    throw new InvalidOperationException("No matching host health checks are configured.");
            }
            catch (Exception) when (!ct.IsCancellationRequested)
            {
                await EmitAsync(envelope, $"{eventPrefix}.failed", "CHECK_FAILED", ct);
                throw new InvalidOperationException("System health checks failed.");
            }

            var status = report.Status.ToString();
            if (requireDegraded && report.Status == HealthStatus.Healthy)
            {
                await EmitAsync(envelope, $"{eventPrefix}.refused", "DEGRADATION_NOT_OBSERVED", ct);
                ct.ThrowIfCancellationRequested();
                return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                    KrptRefusalReason.EvidenceMismatch,
                    "Configured host checks are healthy; degradation was not observed.");
            }
            await EmitAsync(envelope, report.Status == HealthStatus.Healthy
                ? $"{eventPrefix}.completed" : $"{eventPrefix}.failed", status, ct);
            ct.ThrowIfCancellationRequested();
            return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with
            {
                Detail = JsonSerializer.Serialize(new
                {
                    scope, status,
                    checks = report.Entries.OrderBy(entry => entry.Key, StringComparer.Ordinal)
                        .Select(entry => new { name = entry.Key, status = entry.Value.Status.ToString() }),
                }),
            };
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, $"{eventPrefix}.failed", "CANCELLED", auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
                auditTimeout.Token.ThrowIfCancellationRequested();
            }
            catch (Exception)
            {
                throw new InvalidOperationException("System health-check cancellation audit failed.");
            }
            throw new OperationCanceledException("System health checks cancelled.", ct);
        }
    }

    private async Task EmitAsync(KrptEnvelope envelope, string eventType, string status, CancellationToken ct)
    {
        var audit = new KrptHealthCheckAudit(eventType, envelope.CorrelationId, envelope.CausationId,
            DateTimeOffset.UtcNow, envelope.TriggerId, status);
        var loggingFailed = false;
        try
        {
            logger.LogInformation("{KrptHealthCheckAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = eventType[..eventType.LastIndexOf('.')] + ".failed", Status = "LOGGING_FAILED" };
        }
        try
        {
            await auditSink.PublishAsync(audit, ct).WaitAsync(ct);
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("System health-check audit cancelled.", ct);
        }
        catch (InvalidOperationException)
        {
            throw new InvalidOperationException("System health-check audit publication failed.");
        }
        catch (Exception)
        {
            throw new IOException("System health-check audit publication failed.");
        }
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
            throw new InvalidOperationException("System health-check audit logging failed.");
    }
}

public sealed class KrptSystemReadinessHandler(KrptSystemHealthCheckHandler checks) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.READINESS";
    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        checks.HandleSelectedAsync(envelope, Id, "krpt.readiness", "host-readiness",
            registration => registration.Tags.Contains("ready"), false, ct);
}

public sealed class KrptSystemLivenessHandler(KrptSystemHealthCheckHandler checks) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.LIVENESS";
    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        checks.HandleSelectedAsync(envelope, Id, "krpt.liveness", "host-process-only", _ => false, true, ct);
}

public sealed class KrptSystemDegradedHandler(KrptSystemHealthCheckHandler checks) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.DEGRADED";
    public string TriggerId => Id;

    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (envelope.Kind != KrptKind.Alert || envelope.Boundary != KrptBoundary.InternalTruth ||
            envelope.Risk != KrptRisk.Medium || envelope.Authorization != KrptAuthorization.Service ||
            envelope.Version != "1.0.0" || envelope.AuditClassification != "OPERATIONAL" ||
            envelope.DataClassification != "INTERNAL")
            throw new ArgumentException("Invalid system degradation envelope.", nameof(envelope));
        return checks.HandleSelectedAsync(envelope, Id, "krpt.degraded", "host-degradation",
            null, false, ct, requireDegraded: true);
    }
}

public static class KrptHealthCheckRegistration
{
    public static IServiceCollection AddKrptSystemHealthCheck(this IServiceCollection services)
    {
        services.AddHealthChecks();
        services.TryAddTransient<KrptSystemHealthCheckHandler>();
        services.TryAddTransient<KrptSystemReadinessHandler>();
        services.TryAddTransient<KrptSystemLivenessHandler>();
        services.TryAddTransient<KrptSystemDegradedHandler>();
        services.TryAddEnumerable(ServiceDescriptor.Transient<IKrptTriggerHandler, KrptSystemHealthCheckHandler>());
        services.TryAddEnumerable(ServiceDescriptor.Transient<IKrptTriggerHandler, KrptSystemReadinessHandler>());
        services.TryAddEnumerable(ServiceDescriptor.Transient<IKrptTriggerHandler, KrptSystemLivenessHandler>());
        services.TryAddEnumerable(ServiceDescriptor.Transient<IKrptTriggerHandler, KrptSystemDegradedHandler>());
        return services;
    }
}