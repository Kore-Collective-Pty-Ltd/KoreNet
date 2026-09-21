using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Text.Json;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed class KrptSystemRecoveryHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.SYSTEM.RECOVERY";
    public const string MeterName = "KoreNet.Krpt.SystemRecovery";
    private static readonly Meter Meter = new(MeterName, "1.0.0");
    private static readonly Counter<long> Evaluations = Meter.CreateCounter<long>("krpt.system.recovery.evaluations");
    private static readonly Histogram<double> Duration = Meter.CreateHistogram<double>("krpt.system.recovery.duration", "s");
    private readonly KrptSystemRecoveryAdapter _producer;
    private readonly KrptSystemRecoveryContext _context;
    private readonly IKrptRecoveryAuditSink _audit;
    private readonly ILogger<KrptSystemRecoveryHandler> _logger;
    private readonly TimeProvider _clock;
    private readonly TimeSpan _observationInterval;
    private readonly TimeSpan _deadline;

    public KrptSystemRecoveryHandler(KrptSystemRecoveryAdapter producer, KrptSystemRecoveryContext context,
        IKrptRecoveryAuditSink audit, ILogger<KrptSystemRecoveryHandler> logger,
        TimeSpan observationInterval, TimeSpan deadline, TimeProvider? clock = null)
    {
        ArgumentNullException.ThrowIfNull(producer);
        ArgumentNullException.ThrowIfNull(context);
        ArgumentNullException.ThrowIfNull(audit);
        ArgumentNullException.ThrowIfNull(logger);
        if (observationInterval <= TimeSpan.Zero || observationInterval > TimeSpan.FromMinutes(1))
            throw new ArgumentOutOfRangeException(nameof(observationInterval));
        if (deadline <= observationInterval || deadline > TimeSpan.FromMinutes(2))
            throw new ArgumentOutOfRangeException(nameof(deadline));
        _producer = producer;
        _context = context;
        _audit = audit;
        _logger = logger;
        _observationInterval = observationInterval;
        _deadline = deadline;
        _clock = clock ?? TimeProvider.System;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        var started = Stopwatch.GetTimestamp();
        var outcome = "ERROR";
        using var timeout = new CancellationTokenSource(_deadline, _clock);
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct, timeout.Token);
        try
        {
            linked.Token.ThrowIfCancellationRequested();
            var reason = Validate(envelope);
            if (reason is not null)
            {
                outcome = reason;
                await EmitAsync(reason, true, linked.Token);
                return KrptDispatchResult.Refuse(Id, Safe(_context.CorrelationId),
                    KrptRefusalReason.EvidenceMismatch, reason);
            }
            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            {
                outcome = "UNSUPPORTED_MODE";
                await EmitAsync(outcome, true, linked.Token);
                return KrptDispatchResult.Refuse(Id, _context.CorrelationId,
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, outcome);
            }

            var before = await _producer.CaptureAsync(linked.Token);
            await Task.Delay(_observationInterval, _clock, linked.Token);
            var after = await _producer.CaptureAsync(linked.Token);
            var now = _clock.GetUtcNow();
            if (before.CapturedAt < _context.ReceivedAt || after.CapturedAt <= before.CapturedAt ||
                after.CapturedAt > now || now - before.CapturedAt > _deadline)
                outcome = "INVALID_OR_STALE_TIME";
            else if (!before.Checks.Keys.ToHashSet(StringComparer.Ordinal).SetEquals(after.Checks.Keys))
                outcome = "CHECK_SET_CHANGED";
            else if (before.Checks.Values.All(status => status == HealthStatus.Healthy))
                outcome = "NO_PRIOR_DEGRADATION";
            else if (after.Checks.Values.Any(status => status != HealthStatus.Healthy))
                outcome = "RECOVERY_NOT_OBSERVED";
            else
                outcome = "HOST_RECOVERY_OBSERVED";

            var observed = outcome == "HOST_RECOVERY_OBSERVED";
            await EmitAsync(outcome, !observed, linked.Token);
            linked.Token.ThrowIfCancellationRequested();
            var detail = JsonSerializer.Serialize(new
            {
                scope = "same-host-health-check-transition", status = outcome,
                beforeCapturedAt = before.CapturedAt, afterCapturedAt = after.CapturedAt,
                checks = after.Checks.OrderBy(entry => entry.Key, StringComparer.Ordinal).Select(entry => new
                {
                    name = entry.Key, before = before.Checks.TryGetValue(entry.Key, out var prior) ? prior.ToString() : null,
                    after = entry.Value.ToString(),
                }),
                recoveryObserved = observed, recoveryExecuted = false,
                historicalRecoveryVerified = false, restorationVerified = false, externalEffectsVerified = false,
            });
            return observed ? KrptDispatchResult.Ran(Id, _context.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(Id, _context.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (Exception)
        {
            outcome = ct.IsCancellationRequested ? "CANCELLED" : timeout.IsCancellationRequested
                ? "TIMED_OUT" : "PRODUCER_OR_AUDIT_FAILED";
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(outcome, true, auditTimeout.Token);
            }
            catch (Exception)
            {
                throw new InvalidOperationException("System recovery terminal audit failed; delivery is unknown.");
            }
            if (ct.IsCancellationRequested)
                throw new OperationCanceledException(ct);
            throw new InvalidOperationException("System recovery observation or audit failed; delivery is unknown.");
        }
        finally
        {
            var tag = new KeyValuePair<string, object?>("outcome", outcome);
            Evaluations.Add(1, tag);
            Duration.Record(Stopwatch.GetElapsedTime(started).TotalSeconds, tag);
        }
    }

    private string? Validate(KrptEnvelope envelope)
    {
        if (envelope.TriggerId != Id || envelope.Domain != "SYSTEM" || envelope.Kind != KrptKind.Event ||
            envelope.Version != "1.0.0" || envelope.Risk != KrptRisk.Low ||
            envelope.Authorization != KrptAuthorization.Service || envelope.Boundary != KrptBoundary.InternalTruth ||
            envelope.EntityType != "System" ||
            envelope.AuditClassification != "OPERATIONAL" || envelope.DataClassification != "INTERNAL")
            return "INVALID_POLICY";
        if (!Token(_context.TenantId) || !Token(_context.EntityId) || !Token(_context.ActorId) ||
            !Token(_context.SourceEventId) || !Token(_context.CorrelationId) || !Token(_context.CausationId) ||
            !Token(_context.EvidenceReference) || envelope.OrganizationId != _context.TenantId ||
            envelope.EntityId != _context.EntityId || envelope.ActorId != _context.ActorId ||
            envelope.SourceSystem != KrptSystemRecoveryAdapter.Source || envelope.SourceEventId != _context.SourceEventId ||
            envelope.KrptId != _context.SourceEventId || envelope.CorrelationId != _context.CorrelationId ||
            envelope.CausationId != _context.CausationId || envelope.CreatedAt != _context.ReceivedAt ||
            envelope.IdempotencyKey != $"{_context.TenantId}:{KrptSystemRecoveryAdapter.Source}:{_context.SourceEventId}" ||
            envelope.EvidenceReferences is not { Count: 1 } || envelope.EvidenceReferences[0] != _context.EvidenceReference)
            return "CONTEXT_MISMATCH";
        var now = _clock.GetUtcNow();
        return _context.ReceivedAt == default || _context.ReceivedAt > now || now - _context.ReceivedAt > _deadline
            ? "INVALID_OR_STALE_TIME" : null;
    }

    private async Task EmitAsync(string status, bool failed, CancellationToken ct)
    {
        var audit = new KrptRecoveryAudit(failed ? "krpt.system.recovery.failed" : "krpt.system.recovery.observed",
            Safe(_context.CorrelationId), Safe(_context.CausationId), _clock.GetUtcNow(), Id,
            Safe(_context.SourceEventId), status, failed ? "High" : "Info");
        var loggingFailed = false;
        try
        {
            _logger.LogInformation("{KrptSystemRecoveryAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.system.recovery.failed", Status = "LOGGING_FAILED", Severity = "High" };
        }
        await _audit.PublishAsync(audit, ct).WaitAsync(TimeSpan.FromSeconds(5), ct);
        ct.ThrowIfCancellationRequested();
        if (loggingFailed) throw new InvalidOperationException("System recovery audit logging failed.");
    }

    private static bool Token(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');
    private static string Safe(string? value) => Token(value) ? value! : string.Empty;
}