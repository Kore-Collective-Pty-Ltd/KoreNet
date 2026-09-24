using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

public sealed record KrptLatencyPolicy(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string MetricName, int? Percentile, long? ThresholdMicroseconds,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc);

public sealed record KrptLatencyObservation(
    string EvidenceReference, string SourceSystem, string OrganizationId, string EntityId,
    string MetricName, IReadOnlyList<long>? SamplesMicroseconds,
    DateTimeOffset WindowStartUtc, DateTimeOffset WindowEndUtc,
    DateTimeOffset CapturedAtUtc, bool? CompleteWindow);

public sealed record KrptLatencyBreachEvidence(KrptLatencyPolicy Policy, KrptLatencyObservation Observation);

public sealed record KrptLatencyBreachAudit(
    string EventType, string CorrelationId, string? CausationId, DateTimeOffset TimestampUtc,
    string TriggerId, string KrptId, string Status, string? Detail);

public interface IKrptLatencyBreachAuditSink
{
    Task PublishAsync(KrptLatencyBreachAudit audit, CancellationToken ct);
}

public sealed class KrptLatencyBreachHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.OBSERVABILITY.LATENCY_BREACH";
    public const int MaxSamples = 10000;
    public const int MaxContextLength = 512;
    private readonly KrptLatencyBreachEvidence _evidence;
    private readonly IKrptLatencyBreachAuditSink _auditSink;
    private readonly ILogger<KrptLatencyBreachHandler> _logger;

    public KrptLatencyBreachHandler(KrptLatencyBreachEvidence evidence,
        IKrptLatencyBreachAuditSink auditSink, ILogger<KrptLatencyBreachHandler> logger)
    {
        _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
        _auditSink = auditSink ?? throw new ArgumentNullException(nameof(auditSink));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        try
        {
            ct.ThrowIfCancellationRequested();
            if (envelope.TriggerId != Id || envelope.Domain != "OBSERVABILITY" ||
                envelope.Kind != KrptKind.Alert || envelope.Risk != KrptRisk.Medium ||
                envelope.Authorization != KrptAuthorization.Service || envelope.Version != "1.0.0" ||
                !Text(envelope.KrptId) || !Text(envelope.CorrelationId) || !Text(envelope.IdempotencyKey) ||
                (envelope.CausationId is not null && !Text(envelope.CausationId)))
                return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            if (!ValidEvidence(envelope))
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

            var supplied = _evidence.Observation.SamplesMicroseconds!;
            var count = supplied.Count;
            if (count is < 1 or > MaxSamples)
                return await RefuseAsync(envelope, "INVALID_SAMPLES", KrptRefusalReason.EvidenceMismatch, ct);
            var samples = new long[count];
            for (var index = 0; index < count; index++)
            {
                ct.ThrowIfCancellationRequested();
                var sample = supplied[index];
                if (sample < 0)
                    return await RefuseAsync(envelope, "INVALID_SAMPLES", KrptRefusalReason.EvidenceMismatch, ct);
                samples[index] = sample;
            }

            var percentile = _evidence.Policy.Percentile!.Value;
            var threshold = _evidence.Policy.ThresholdMicroseconds!.Value;
            await EmitAsync(envelope, "started", "VALIDATING_SUPPLIED_EVIDENCE", null, ct);
            ct.ThrowIfCancellationRequested();
            Array.Sort(samples);
            var rank = checked((percentile * count + 99) / 100);
            var observed = samples[rank - 1];
            var breached = observed > threshold;
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-complete-window-latency-breach",
                provenance = "caller-supplied-unverified",
                sourceAuthenticityVerified = false,
                adoptedPolicyVerified = false,
                windowCompletenessVerified = false,
                percentile,
                sampleCount = count,
                nearestRank = rank,
                thresholdMicroseconds = threshold,
                observedMicroseconds = observed,
                breached,
                assertionSupported = breached,
                formula = "rank = (percentile * sampleCount + 99) / 100; sortedSamples[rank - 1] > thresholdMicroseconds",
            });
            ct.ThrowIfCancellationRequested();
            await EmitAsync(envelope, breached ? "completed" : "failed",
                breached ? "BREACH_SUPPORTED" : "ASSERTION_CONTRADICTED", detail, ct);
            ct.ThrowIfCancellationRequested();
            return breached
                ? KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            await EmitTerminalAsync(envelope, "cancelled", "CANCELLED", ct);
            throw new OperationCanceledException(ct);
        }
        catch (Exception)
        {
            await EmitTerminalAsync(envelope, "failed", "VALIDATION_OR_AUDIT_FAILED");
            throw new InvalidOperationException("Latency validation or audit delivery failed.");
        }
    }

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        var policy = _evidence.Policy;
        var observation = _evidence.Observation;
        if (policy is null || observation is null || !Text(envelope.OrganizationId) ||
            !Text(envelope.EntityId) || !Text(envelope.SourceSystem) || !Utc(envelope.CreatedAt) ||
            envelope.Boundary is not (KrptBoundary.InternalTruth or KrptBoundary.ExternalUnverifiedClaim) ||
            envelope.PolicyReferences is not { Count: 1 } || envelope.EvidenceReferences is not { Count: 1 })
            return false;

        return Text(policy.EvidenceReference) && Text(observation.EvidenceReference) &&
            policy.EvidenceReference != observation.EvidenceReference &&
            envelope.PolicyReferences[0] == policy.EvidenceReference &&
            envelope.EvidenceReferences[0] == observation.EvidenceReference &&
            policy.OrganizationId == envelope.OrganizationId && observation.OrganizationId == envelope.OrganizationId &&
            policy.EntityId == envelope.EntityId && observation.EntityId == envelope.EntityId &&
            policy.SourceSystem == envelope.SourceSystem && observation.SourceSystem == envelope.SourceSystem &&
            Text(policy.MetricName) && observation.MetricName == policy.MetricName &&
            policy.Percentile is >= 1 and <= 100 && policy.ThresholdMicroseconds is >= 0 &&
            observation.SamplesMicroseconds is not null && observation.CompleteWindow == true &&
            Utc(policy.WindowStartUtc) && Utc(policy.WindowEndUtc) && policy.WindowStartUtc < policy.WindowEndUtc &&
            Utc(observation.WindowStartUtc) && Utc(observation.WindowEndUtc) &&
            observation.WindowStartUtc == policy.WindowStartUtc && observation.WindowEndUtc == policy.WindowEndUtc &&
            Utc(observation.CapturedAtUtc) && observation.CapturedAtUtc >= policy.WindowEndUtc &&
            observation.CapturedAtUtc <= envelope.CreatedAt;
    }

    private static bool Utc(DateTimeOffset value) => value != default && value.Offset == TimeSpan.Zero;

    private static bool Text(string? value)
    {
        if (string.IsNullOrWhiteSpace(value) || value.Length > MaxContextLength) return false;
        for (var index = 0; index < value.Length; index++)
        {
            if (char.IsControl(value[index])) return false;
            if (!char.IsSurrogate(value[index])) continue;
            if (!char.IsHighSurrogate(value[index]) || index + 1 >= value.Length ||
                !char.IsLowSurrogate(value[++index])) return false;
        }
        return true;
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string status,
        KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "refused", status, null, ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, reason, status);
    }

    private async Task EmitTerminalAsync(KrptEnvelope envelope, string eventType, string status,
        CancellationToken callerToken = default)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
        try
        {
            await EmitAsync(envelope, eventType, status, null, timeout.Token).WaitAsync(timeout.Token);
        }
        catch (OperationCanceledException) when (timeout.IsCancellationRequested && callerToken.IsCancellationRequested)
        {
            throw new OperationCanceledException("Latency cancellation audit delivery timed out.", callerToken);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Latency terminal audit delivery failed or timed out.");
        }
    }

    private async Task EmitAsync(KrptEnvelope envelope, string eventType, string status,
        string? detail, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var audit = new KrptLatencyBreachAudit("krpt.latency." + eventType,
            Text(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
            Text(envelope.CausationId) ? envelope.CausationId : null,
            DateTimeOffset.UtcNow, Id, Text(envelope.KrptId) ? envelope.KrptId : "invalid", status, detail);
        var loggingFailed = false;
        try
        {
            _logger.LogInformation("{KrptLatencyBreachAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
            audit = audit with { EventType = "krpt.latency.failed", Status = "LOGGING_FAILED", Detail = null };
        }
        await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
            throw new InvalidOperationException("Latency audit logging failed.");
    }
}