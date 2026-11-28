using System.Globalization;
using System.Numerics;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptMetricSample(DateTimeOffset TimestampUtc, long Value);

public sealed record KrptMetricEvidence(string OrganizationId, string EntityId, string SourceSystem,
    string EvidenceReference, string Name, string Unit, IReadOnlyList<KrptMetricSample> Samples);

public sealed record KrptMetricAudit(string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status, KrptMetricEvidence? Metric = null);

public interface IKrptMetricAuditSink
{
    Task PublishAsync(KrptMetricAudit audit, CancellationToken ct);
}

public sealed class KrptMetricHandler(KrptMetricEvidence evidence, IKrptMetricAuditSink sink) : IKrptTriggerHandler
{
    public const string Id = "KRPT.OBSERVABILITY.METRIC";
    public const int MaxSamples = 10000;
    private readonly KrptMetricEvidence _evidence = evidence ?? throw new ArgumentNullException(nameof(evidence));
    private readonly IKrptMetricAuditSink _sink = sink ?? throw new ArgumentNullException(nameof(sink));
    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        try
        {
            ct.ThrowIfCancellationRequested();
            if (envelope.TriggerId != Id || envelope.Domain != "OBSERVABILITY" || envelope.Kind != KrptKind.Event ||
                envelope.Risk != KrptRisk.Low || envelope.Authorization != KrptAuthorization.Service ||
                envelope.Boundary != KrptBoundary.InternalTruth || envelope.Version != "1.0.0" ||
                envelope.AuditClassification != "OPERATIONAL" || envelope.DataClassification != "INTERNAL" ||
                !Token(envelope.KrptId) || !Token(envelope.CorrelationId) ||
                (envelope.CausationId is not null && !Token(envelope.CausationId)) ||
                !Token(envelope.IdempotencyKey))
                return await Refuse(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);
            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await Refuse(envelope, "UNSUPPORTED_MODE", envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            KrptMetricEvidence? snapshot;
            try { snapshot = Snapshot(envelope, ct); }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
            catch (Exception)
            {
                return await Refuse(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);
            }
            if (snapshot is null)
                return await Refuse(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);
            await Emit(envelope, "started", "VALIDATING_SUPPLIED_METRIC", null, ct);
            var total = BigInteger.Zero;
            var minimum = long.MaxValue;
            var maximum = long.MinValue;
            foreach (var sample in snapshot.Samples)
            {
                ct.ThrowIfCancellationRequested();
                total += sample.Value;
                minimum = Math.Min(minimum, sample.Value);
                maximum = Math.Max(maximum, sample.Value);
            }
            await Emit(envelope, "completed", "SUPPLIED_METRIC_RECORDED", snapshot, ct);
            return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
            {
                Detail = JsonSerializer.Serialize(new
                {
                    scope = "supplied-integer-metric-batch", count = snapshot.Samples.Count, minimum, maximum,
                    total = total.ToString(CultureInfo.InvariantCulture), sourceAuthenticityVerified = false,
                    sourceCompletenessVerified = false, persistentDeduplicationVerified = false,
                }),
            };
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try { await Emit(envelope, "cancelled", "CANCELLED", null, deadline.Token); }
            catch (Exception) { throw new InvalidOperationException("Metric cancellation audit failed."); }
            throw new OperationCanceledException("Metric ingestion cancelled.", ct);
        }
    }

    private KrptMetricEvidence? Snapshot(KrptEnvelope envelope, CancellationToken ct)
    {
        if (!Token(_evidence.OrganizationId) || !Token(_evidence.EntityId) || !Token(_evidence.SourceSystem) ||
            !Token(_evidence.EvidenceReference) || !Token(_evidence.Name) || !Token(_evidence.Unit) ||
            _evidence.OrganizationId != envelope.OrganizationId || _evidence.EntityId != envelope.EntityId ||
            _evidence.SourceSystem != envelope.SourceSystem || envelope.PolicyReferences is not { Count: 0 } ||
            envelope.EvidenceReferences is not { Count: 1 } || envelope.EvidenceReferences[0] != _evidence.EvidenceReference ||
            envelope.CreatedAt == default || envelope.CreatedAt.Offset != TimeSpan.Zero ||
            envelope.CreatedAt > DateTimeOffset.UtcNow || _evidence.Samples is not { Count: > 0 and <= MaxSamples })
            return null;
        var samples = new List<KrptMetricSample>();
        DateTimeOffset? previous = null;
        foreach (var sample in _evidence.Samples)
        {
            ct.ThrowIfCancellationRequested();
            if (samples.Count == MaxSamples || sample is null || sample.TimestampUtc == default ||
                sample.TimestampUtc.Offset != TimeSpan.Zero || sample.TimestampUtc > envelope.CreatedAt ||
                (previous.HasValue && sample.TimestampUtc <= previous.Value)) return null;
            samples.Add(sample);
            previous = sample.TimestampUtc;
        }
        return samples.Count == 0 ? null : _evidence with { Samples = samples.AsReadOnly() };
    }

    private async Task<KrptDispatchResult> Refuse(KrptEnvelope envelope, string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await Emit(envelope, "refused", status, null, ct);
        return KrptDispatchResult.Refuse(Id, Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid", reason, status);
    }

    private async Task Emit(KrptEnvelope envelope, string phase, string status, KrptMetricEvidence? metric, CancellationToken ct)
    {
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            deadline.Token.ThrowIfCancellationRequested();
            await _sink.PublishAsync(new KrptMetricAudit("krpt.metric." + phase,
                Token(envelope.CorrelationId) ? envelope.CorrelationId : "invalid",
                Token(envelope.CausationId) ? envelope.CausationId : null,
                DateTimeOffset.UtcNow, Id, status, metric), deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        { throw new OperationCanceledException("Metric audit cancelled.", ct); }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        { throw KrptAuditDelivery.Timeout("Metric audit delivery"); }
        catch (Exception) { throw new InvalidOperationException("Metric audit delivery failed."); }
    }

    private static bool Token(string? value) => value is { Length: > 0 and <= 128 } &&
        char.IsAsciiLetterOrDigit(value[0]) && value.All(character =>
            char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');
}