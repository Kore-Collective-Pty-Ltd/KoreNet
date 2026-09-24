using System.Text.Json;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed class KrptSystemStartProducer : IDisposable
{
    private readonly IHostApplicationLifetime _lifetime;
    private readonly KrptTriggerRegistry _registry;
    private readonly string _tenantId;
    private readonly string _serviceId;
    private readonly string _instanceId;
    private readonly TimeProvider _clock;
    private readonly CancellationTokenRegistration _registration;
    private readonly TaskCompletionSource<KrptEnvelope> _started = new(TaskCreationOptions.RunContinuationsAsynchronously);
    private KrptEnvelope? _observation;
    private int _disposed;

    public KrptSystemStartProducer(IHostApplicationLifetime lifetime, KrptTriggerRegistry registry,
        string tenantId, string serviceId, string instanceId, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(lifetime);
        ArgumentNullException.ThrowIfNull(registry);
        if (!ValidToken(tenantId) || !ValidToken(serviceId) || !ValidToken(instanceId))
            throw new ArgumentException("Trusted tenant, service and process-instance identifiers are required.");
        _lifetime = lifetime;
        _registry = registry;
        _tenantId = tenantId;
        _serviceId = serviceId;
        _instanceId = instanceId;
        _clock = clock ?? TimeProvider.System;
        var spec = registry.Get(KrptSystemStartHandler.Id);
        if (registry.SchemaVersion != "1.0.0" || spec.Domain != "SYSTEM" || spec.Kind != KrptKind.Event ||
            spec.Mode != KrptExecutionMode.Observe || spec.Risk != KrptRisk.Low ||
            spec.Authorization != KrptAuthorization.Service || spec.Boundary != KrptBoundary.InternalTruth ||
            spec.RequiresExternalAuthority || spec.AuditClassification != "OPERATIONAL" ||
            spec.DataClassification != "INTERNAL" || spec.IsGated || spec.RunbookId is not null ||
            spec.ApprovalPolicyKey is not null || spec.RbacRoles.Count != 0)
            throw new KrptRegistryException("Start producer requires the current observation-only SYSTEM contract.");
        if (lifetime.ApplicationStarted.IsCancellationRequested)
            throw new InvalidOperationException("Start observation must be registered before ApplicationStarted.");
        _registration = lifetime.ApplicationStarted.Register(Capture);
    }

    public KrptEnvelope? Observation => Volatile.Read(ref _observation);

    public bool IsCurrent => Volatile.Read(ref _disposed) == 0 && _lifetime.ApplicationStarted.IsCancellationRequested &&
        !_lifetime.ApplicationStopping.IsCancellationRequested && !_lifetime.ApplicationStopped.IsCancellationRequested;

    public Task<KrptEnvelope> WaitForObservationAsync(CancellationToken ct) => _started.Task.WaitAsync(ct);

    private void Capture()
    {
        var spec = _registry.Get(KrptSystemStartHandler.Id);
        var eventId = Guid.NewGuid().ToString("D");
        var observation = new KrptEnvelope
        {
            TriggerId = spec.Id, KrptId = eventId, Kind = spec.Kind, Domain = spec.Domain,
            Version = _registry.SchemaVersion, CorrelationId = eventId, CausationId = null,
            IdempotencyKey = eventId, ExecutionMode = spec.Mode, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary,
            OrganizationId = _tenantId, ActorId = _serviceId, SourceSystem = _serviceId,
            SourceEventId = eventId, EntityId = _instanceId, EntityType = "host-process",
            CurrentState = "ApplicationStarted", EvidenceReferences = Array.AsReadOnly(new[] { eventId }),
            AuditClassification = spec.AuditClassification, DataClassification = spec.DataClassification,
            CreatedAt = _clock.GetUtcNow(),
        };
        Interlocked.CompareExchange(ref _observation, observation, null);
        _started.TrySetResult(Observation!);
    }

    internal static bool ValidToken(string? value) => !string.IsNullOrWhiteSpace(value) &&
        value.Length <= 256 && !value.Any(char.IsControl);

    public void Dispose()
    {
        Interlocked.Exchange(ref _disposed, 1);
        _registration.Dispose();
        _started.TrySetCanceled();
    }
}

public sealed record KrptSystemStartAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string IdempotencyKey, string TenantId,
    string SourceSystem, string SourceEventId, string EntityId, DateTimeOffset ObservedAtUtc,
    string Status, string Severity);

public interface IKrptSystemStartAuditSink
{
    Task PublishAsync(KrptSystemStartAudit audit, CancellationToken ct);
}

public sealed record KrptSystemStartEvaluation(
    string Scope, string Status, bool ApplicationStartedObserved, bool? ReadinessAssessed,
    bool? ExternalAvailabilityAssessed, bool ServiceStartExecuted);

public sealed class KrptSystemStartHandler(
    KrptSystemStartProducer producer, IKrptSystemStartAuditSink auditSink,
    ILogger<KrptSystemStartHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.START";
    private readonly SemaphoreSlim _evaluationLock = new(1, 1);
    private KrptDispatchResult? _accepted;
    private bool _auditAttempted;
    public string TriggerId => Id;

    public async Task RecordObservationAsync(CancellationToken ct)
    {
        var observation = producer.Observation;
        if (observation is null || !producer.IsCurrent)
            throw new InvalidOperationException("Current ApplicationStarted evidence is required.");
        await _evaluationLock.WaitAsync(ct);
        try
        {
            if (_auditAttempted)
                throw new InvalidOperationException("START audit was already attempted; no blind replay is permitted.");
            _auditAttempted = true;
            await EmitWithFailureRoutingAsync(observation, "OBSERVE_ONLY", ct);
        }
        finally
        {
            _evaluationLock.Release();
        }
    }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "Start evidence evaluation requires explicit Validate mode; it never starts a service.");
        var observation = producer.Observation;
        if (observation is null || !producer.IsCurrent || !Matches(envelope, observation))
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "Current in-process ApplicationStarted evidence is required.");

        await _evaluationLock.WaitAsync(ct);
        try
        {
            if (!producer.IsCurrent)
                return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                    KrptRefusalReason.EvidenceMismatch, "The observed host process is no longer current.");
            if (_accepted is not null) return _accepted;
            if (_auditAttempted)
                return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                    "Start audit acceptance is unresolved; reconcile its event ID before any replay.");

            _auditAttempted = true;
            await EmitWithFailureRoutingAsync(observation, "HOST_STARTED_OBSERVED", ct);

            _accepted = KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
            {
                Detail = JsonSerializer.Serialize(new KrptSystemStartEvaluation("host-process-lifecycle",
                    "HOST_STARTED_OBSERVED", true, null, null, false)),
            };
            return _accepted;
        }
        finally
        {
            _evaluationLock.Release();
        }
    }

    private static bool Matches(KrptEnvelope envelope, KrptEnvelope observation) =>
        envelope.EvidenceReferences is { Count: 1 } &&
        envelope.EvidenceReferences.SequenceEqual(observation.EvidenceReferences, StringComparer.Ordinal) &&
        envelope with { ExecutionMode = KrptExecutionMode.Observe, EvidenceReferences = observation.EvidenceReferences } == observation;

    private async Task EmitWithFailureRoutingAsync(KrptEnvelope observation, string status, CancellationToken ct)
    {
        try
        {
            await EmitAsync(observation, "observed", status, "INFO", ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            await EmitFailureAsync(observation, "AUDIT_CANCELLED_ACCEPTANCE_UNKNOWN");
            throw new OperationCanceledException("Start audit acceptance is unresolved.", ct);
        }
        catch (Exception)
        {
            await EmitFailureAsync(observation, "AUDIT_ACCEPTANCE_UNKNOWN");
            throw new InvalidOperationException("Start audit acceptance is unresolved.");
        }
    }

    private async Task EmitFailureAsync(KrptEnvelope observation, string status)
    {
        using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            await EmitAsync(observation, "failed", status, "HIGH", deadline.Token);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Start audit and failure notification acceptance are unresolved.");
        }
    }

    private async Task EmitAsync(KrptEnvelope observation, string phase, string status, string severity, CancellationToken ct)
    {
        var audit = new KrptSystemStartAudit($"krpt.system.start.{phase}", observation.CorrelationId,
            observation.CausationId, DateTimeOffset.UtcNow, Id, observation.KrptId,
            observation.IdempotencyKey + ":" + phase, observation.OrganizationId!, observation.SourceSystem!,
            observation.SourceEventId!, observation.EntityId!, observation.CreatedAt, status, severity);
        var loggingFailed = false;
        try
        {
            logger.LogInformation("{KrptSystemStartAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.system.start.failed", Status = "LOGGING_FAILED", Severity = "HIGH",
                IdempotencyKey = observation.IdempotencyKey + ":logging-failed" };
        }
        await auditSink.PublishAsync(audit, ct).WaitAsync(ct);
        if (loggingFailed) throw new InvalidOperationException("Start audit logging failed.");
    }
}