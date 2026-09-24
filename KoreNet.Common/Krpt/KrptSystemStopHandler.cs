using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptSystemStopAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string TenantId, string EntityId, string SourceEventId,
    string Status, string Severity);

public interface IKrptSystemStopAuditSink
{
    Task PublishAsync(KrptSystemStopAudit audit, CancellationToken ct);
}

public sealed class KrptSystemStopHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.STOP";
    public const string Source = "KoreNet.API.HostLifetime";
    private readonly KrptEnvelope _observed;
    private readonly Func<bool> _isStopping;
    private readonly IKrptSystemStopAuditSink _audit;
    private readonly ILogger<KrptSystemStopHandler> _logger;
    private readonly TimeProvider _clock;
    private readonly TimeSpan _observationWindow;

    public KrptSystemStopHandler(KrptEnvelope observed, Func<bool> isStopping,
        IKrptSystemStopAuditSink audit, ILogger<KrptSystemStopHandler> logger,
        TimeSpan observationWindow, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(observed);
        ArgumentNullException.ThrowIfNull(isStopping);
        ArgumentNullException.ThrowIfNull(audit);
        ArgumentNullException.ThrowIfNull(logger);
        if (observationWindow <= TimeSpan.Zero || observationWindow > TimeSpan.FromMinutes(5))
            throw new ArgumentOutOfRangeException(nameof(observationWindow));
        _observed = observed with
        {
            EvidenceReferences = Array.AsReadOnly(observed.EvidenceReferences.ToArray()),
            PolicyReferences = Array.AsReadOnly(observed.PolicyReferences.ToArray()),
            ExternalSystemReferences = Array.AsReadOnly(observed.ExternalSystemReferences.ToArray()),
        };
        _isStopping = isStopping;
        _audit = audit;
        _logger = logger;
        _observationWindow = observationWindow;
        _clock = clock ?? TimeProvider.System;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!Matches(envelope))
        {
            await RecordAsync("failed", "HOST_STOP_EVIDENCE_MISMATCH", ct);
            return KrptDispatchResult.Refuse(Id, _observed.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, "A current, bound ApplicationStopping signal is required.");
        }

        await RecordAsync("observed", "HOST_STOPPING_OBSERVED", ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Ran(Id, _observed.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                scope = "in-process-host-lifetime", state = "Stopping", stoppingObserved = true,
                shutdownCompleted = (bool?)null, shutdownInitiatedByHandler = false,
                financialStateChanged = false, sourceEventId = _observed.SourceEventId,
                observedAtUtc = _observed.CreatedAt,
            }),
        };
    }

    public Task RecordDispatchRefusalAsync(CancellationToken ct) =>
        RecordAsync("failed", "HOST_STOP_DISPATCH_REFUSED", ct);

    public Task RecordDeliveryFailureAsync(CancellationToken ct) =>
        RecordAsync("failed", "HOST_STOP_DELIVERY_UNCONFIRMED", ct);

    private bool Matches(KrptEnvelope envelope)
    {
        var age = _clock.GetUtcNow() - _observed.CreatedAt;
        return _isStopping() && age >= TimeSpan.Zero && age <= _observationWindow &&
            envelope.TriggerId == Id && envelope.Domain == "SYSTEM" && envelope.Version == "1.0.0" &&
            envelope.Kind == KrptKind.Event && envelope.Risk == KrptRisk.Low &&
            envelope.Authorization == KrptAuthorization.Service && envelope.ExecutionMode == KrptExecutionMode.Observe &&
            envelope.Boundary == KrptBoundary.InternalTruth && envelope.SourceSystem == Source &&
            envelope.CurrentState == "Stopping" && envelope.RequestedState is null &&
            envelope.EntityType == "HostProcess" && envelope.Outcome == KrptOutcome.Pending &&
            envelope.AuditClassification == "OPERATIONAL" && envelope.DataClassification == "INTERNAL" &&
            envelope.CreatedAt.Offset == TimeSpan.Zero && envelope.CreatedAt != default &&
            ValidToken(envelope.OrganizationId) && ValidToken(envelope.EntityId) && ValidToken(envelope.ActorId) &&
            ValidToken(envelope.CorrelationId) && ValidToken(envelope.KrptId) && ValidToken(envelope.IdempotencyKey) &&
            ValidToken(envelope.SourceEventId) && envelope.CausationId == envelope.SourceEventId &&
            envelope.EvidenceReferences is { Count: 1 } &&
            envelope.EvidenceReferences.SequenceEqual(_observed.EvidenceReferences, StringComparer.Ordinal) &&
            envelope.PolicyReferences is not null && envelope.ExternalSystemReferences is not null &&
            envelope.PolicyReferences.SequenceEqual(_observed.PolicyReferences, StringComparer.Ordinal) &&
            envelope.ExternalSystemReferences.SequenceEqual(_observed.ExternalSystemReferences, StringComparer.Ordinal) &&
            envelope with
            {
                EvidenceReferences = _observed.EvidenceReferences,
                PolicyReferences = _observed.PolicyReferences,
                ExternalSystemReferences = _observed.ExternalSystemReferences,
            } == _observed;
    }

    public static bool ValidToken(string? value) => !string.IsNullOrWhiteSpace(value) &&
        value.Length <= 256 && !value.Any(char.IsControl);

    private async Task RecordAsync(string phase, string status, CancellationToken ct)
    {
        var audit = new KrptSystemStopAudit($"krpt.system.stop.{phase}", _observed.CorrelationId,
            _observed.CausationId, _clock.GetUtcNow(), Id, _observed.KrptId,
            _observed.OrganizationId!, _observed.EntityId!, _observed.SourceEventId!, status,
            phase == "failed" ? "HIGH" : "INFO");
        var loggingFailed = false;
        try
        {
            _logger.LogInformation("{KrptSystemStopAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.system.stop.failed", Status = "HOST_STOP_LOGGING_FAILED", Severity = "HIGH" };
        }
        await _audit.PublishAsync(audit, ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        if (loggingFailed) throw new InvalidOperationException("STOP audit logging failed.");
    }
}