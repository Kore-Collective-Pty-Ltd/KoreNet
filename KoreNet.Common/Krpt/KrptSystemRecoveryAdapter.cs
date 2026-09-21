using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace KoreNet.Common.Krpt;

public sealed record KrptSystemRecoveryContext(
    string TenantId, string EntityId, string ActorId, string SourceEventId,
    string CorrelationId, string CausationId, string EvidenceReference, DateTimeOffset ReceivedAt);

public sealed class KrptSystemRecoveryAdapter
{
    public const string Source = "Microsoft.Extensions.Diagnostics.HealthChecks.HealthCheckService";
    public const int MaxChecks = 128;
    private readonly HealthCheckService _healthChecks;
    private readonly TimeProvider _clock;

    public KrptSystemRecoveryAdapter(HealthCheckService healthChecks, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(healthChecks);
        _healthChecks = healthChecks;
        _clock = clock ?? TimeProvider.System;
    }

    internal sealed record Sample(DateTimeOffset CapturedAt, IReadOnlyDictionary<string, HealthStatus> Checks);

    internal async Task<Sample> CaptureAsync(CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var report = await _healthChecks.CheckHealthAsync(ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        if (report.Entries.Count is 0 or > MaxChecks || report.Entries.Any(entry =>
                string.IsNullOrWhiteSpace(entry.Key) || entry.Key.Length > 128 || !Enum.IsDefined(entry.Value.Status)))
            throw new InvalidOperationException("Host recovery requires a bounded, nonempty set of valid health checks.");
        return new(_clock.GetUtcNow(), report.Entries.ToDictionary(entry => entry.Key,
            entry => entry.Value.Status, StringComparer.Ordinal));
    }

    public static KrptEnvelope CreateEnvelope(KrptTriggerRegistry registry, KrptSystemRecoveryContext context)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(context);
        var spec = registry.Get(KrptSystemRecoveryHandler.Id);
        if (registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event || spec.Risk != KrptRisk.Low ||
            spec.Authorization != KrptAuthorization.Service || spec.Mode != KrptExecutionMode.Observe ||
            spec.Boundary != KrptBoundary.InternalTruth || spec.RequiresExternalAuthority ||
            spec.AuditClassification != "OPERATIONAL" || spec.DataClassification != "INTERNAL")
            throw new InvalidOperationException("System recovery catalog policy changed; integration review required.");
        return new KrptEnvelope
        {
            TriggerId = spec.Id, Domain = spec.Domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, ExecutionMode = spec.Mode, Boundary = spec.Boundary,
            Version = registry.SchemaVersion, KrptId = context.SourceEventId,
            IdempotencyKey = $"{context.TenantId}:{Source}:{context.SourceEventId}",
            OrganizationId = context.TenantId, EntityId = context.EntityId, EntityType = "System",
            ActorId = context.ActorId, SourceSystem = Source, SourceEventId = context.SourceEventId,
            CorrelationId = context.CorrelationId, CausationId = context.CausationId,
            EvidenceReferences = [context.EvidenceReference], CreatedAt = context.ReceivedAt,
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
        };
    }
}