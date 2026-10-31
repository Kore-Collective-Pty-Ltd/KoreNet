using System.Text;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptConfigObservation(
    string Json, string EvidenceReference, string SourceSystem,
    string OrganizationId, string EntityId, DateTimeOffset ObservedAtUtc);

public sealed record KrptConfigDriftEvidence(
    string CorrelationId, string KrptId, string? CausationId,
    KrptConfigObservation Baseline, KrptConfigObservation Observed);

public sealed record KrptConfigDriftAudit(
    string EventType, string? CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status);

/// <summary>
/// Required audit delivery boundary. Implementations must log and route failures through
/// the operational error/alert infrastructure and throw when delivery is not acknowledged.
/// Only redacted lifecycle metadata is supplied, never configuration or evidence objects.
/// </summary>
public interface IKrptConfigDriftAuditSink
{
    Task PublishAsync(KrptConfigDriftAudit audit, CancellationToken ct);
}

public sealed class KrptConfigDriftHandler : IKrptTriggerHandler
{
    public const string Id = "KRPT.CONFIG.DRIFT";
    public const int MaxJsonBytes = 65536;
    public const int MaxDepth = 32;
    public const int MaxNodes = 8192;
    private static readonly Encoding StrictUtf8 = new UTF8Encoding(false, true);
    private readonly KrptConfigDriftEvidence _evidence;
    private readonly IKrptConfigDriftAuditSink _auditSink;

    public KrptConfigDriftHandler(KrptConfigDriftEvidence evidence, IKrptConfigDriftAuditSink auditSink)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        ArgumentNullException.ThrowIfNull(auditSink);
        _evidence = evidence;
        _auditSink = auditSink;
    }

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        try
        {
            ct.ThrowIfCancellationRequested();
            if (!ValidEnvelope(envelope))
                return await RefuseAsync(envelope, "INVALID_CONTEXT", KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe
                        ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            envelope = envelope with
            {
                EvidenceReferences = envelope.EvidenceReferences is { Count: 2 } references
                    ? new[] { references[0], references[1] } : [],
            };
            await EmitAsync(envelope, "started", "VALIDATING_SUPPLIED_CONFIGURATION", ct);
            if (!ValidEvidence(envelope))
                return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

            JsonDocument? baseline = null;
            JsonDocument? observed = null;
            try
            {
                baseline = ParseObject(_evidence.Baseline.Json, ct);
                observed = ParseObject(_evidence.Observed.Json, ct);
                var counts = new DifferenceCounts();
                Compare(baseline.RootElement, observed.RootElement, counts, ct);
                var divergent = counts.Added + counts.Removed + counts.Changed > 0;
                var detail = JsonSerializer.Serialize(new
                {
                    scope = "supplied-configuration-comparison",
                    provenance = "caller-supplied-unverified",
                    trustedProductionDriftVerified = false,
                    divergent,
                    added = counts.Added,
                    removed = counts.Removed,
                    changed = counts.Changed,
                    comparison = "Ordinal decoded keys/strings; object order ignored; arrays positional; number tokens exact.",
                    counting = "Missing or type-changed subtrees count once; other differences recurse.",
                });
                ct.ThrowIfCancellationRequested();
                await EmitAsync(envelope, "completed", divergent ? "SUPPLIED_DIVERGENCE" : "SUPPLIED_EQUAL", ct);
                ct.ThrowIfCancellationRequested();
                return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with { Detail = detail };
            }
            catch (JsonException)
            {
                return await RefuseAsync(envelope, "MALFORMED_JSON", KrptRefusalReason.EvidenceMismatch, ct);
            }
            catch (EncoderFallbackException)
            {
                return await RefuseAsync(envelope, "MALFORMED_JSON", KrptRefusalReason.EvidenceMismatch, ct);
            }
            finally
            {
                baseline?.Dispose();
                observed?.Dispose();
            }
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "cancelled", "CANCELLED", auditTimeout.Token);
            }
            catch (OperationCanceledException) when (auditTimeout.IsCancellationRequested)
            {
                throw new OperationCanceledException("Configuration comparison cancellation audit delivery timed out.", ct);
            }
            throw new OperationCanceledException(ct);
        }
    }

    private static bool ValidEnvelope(KrptEnvelope? envelope) =>
        envelope is not null && envelope.TriggerId == Id && envelope.Domain == "SYSTEM" &&
        envelope.Kind == KrptKind.Alert && envelope.Risk == KrptRisk.Medium &&
        envelope.Authorization == KrptAuthorization.Service && envelope.Boundary == KrptBoundary.InternalTruth &&
        envelope.AuditClassification == "OPERATIONAL" && envelope.DataClassification == "INTERNAL" &&
        envelope.Version == "1.0.0" && ValidUuid(envelope.CorrelationId) && ValidUuid(envelope.KrptId) &&
        (envelope.CausationId is null || ValidUuid(envelope.CausationId)) && ValidToken(envelope.IdempotencyKey) &&
        ValidToken(envelope.OrganizationId) && ValidToken(envelope.EntityId) &&
        envelope.CreatedAt != default && envelope.CreatedAt.Offset == TimeSpan.Zero;

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        if (_evidence.CorrelationId != envelope.CorrelationId || _evidence.KrptId != envelope.KrptId ||
            _evidence.CausationId != envelope.CausationId ||
            _evidence.Baseline is null || _evidence.Observed is null ||
            envelope.EvidenceReferences is null || envelope.EvidenceReferences.Count != 2 ||
            !envelope.EvidenceReferences.All(ValidToken))
            return false;

        var references = new HashSet<string>(envelope.EvidenceReferences, StringComparer.Ordinal);
        if (references.Count != 2 || _evidence.Baseline.EvidenceReference == _evidence.Observed.EvidenceReference)
            return false;
        foreach (var observation in new[] { _evidence.Baseline, _evidence.Observed })
        {
            if (!ValidToken(observation.SourceSystem) || !ValidToken(observation.EvidenceReference) ||
                !references.Contains(observation.EvidenceReference) || observation.OrganizationId != envelope.OrganizationId ||
                observation.EntityId != envelope.EntityId || observation.ObservedAtUtc == default ||
                observation.ObservedAtUtc.Offset != TimeSpan.Zero || observation.ObservedAtUtc > envelope.CreatedAt ||
                string.IsNullOrWhiteSpace(observation.Json) || observation.Json.Length > MaxJsonBytes)
                return false;
        }
        return _evidence.Baseline.ObservedAtUtc <= _evidence.Observed.ObservedAtUtc;
    }

    private static bool ValidToken(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');

    private static bool ValidUuid(string? value) => value is { Length: 36 } &&
        Guid.TryParseExact(value, "D", out var parsed) && parsed != Guid.Empty;

    private static JsonDocument ParseObject(string json, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (StrictUtf8.GetByteCount(json) > MaxJsonBytes) throw new JsonException();
        var document = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = MaxDepth });
        try
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object) throw new JsonException();
            var nodes = 0;
            ValidateTree(document.RootElement, ref nodes, ct);
            return document;
        }
        catch
        {
            document.Dispose();
            throw;
        }
    }

    private static void ValidateTree(JsonElement element, ref int nodes, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (++nodes > MaxNodes) throw new JsonException();
        try
        {
            if (element.ValueKind == JsonValueKind.Object)
            {
                var names = new HashSet<string>(StringComparer.Ordinal);
                foreach (var property in element.EnumerateObject())
                {
                    if (!names.Add(property.Name)) throw new JsonException();
                    ValidateTree(property.Value, ref nodes, ct);
                }
            }
            else if (element.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in element.EnumerateArray()) ValidateTree(item, ref nodes, ct);
            }
            else if (element.ValueKind == JsonValueKind.String)
            {
                _ = element.GetString();
            }
        }
        catch (InvalidOperationException)
        {
            throw new JsonException();
        }
    }

    private static void Compare(JsonElement baseline, JsonElement observed, DifferenceCounts counts, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        if (baseline.ValueKind != observed.ValueKind)
        {
            counts.Changed++;
            return;
        }
        switch (baseline.ValueKind)
        {
            case JsonValueKind.Object:
                var remaining = new Dictionary<string, JsonElement>(StringComparer.Ordinal);
                foreach (var property in observed.EnumerateObject())
                {
                    ct.ThrowIfCancellationRequested();
                    remaining.Add(property.Name, property.Value);
                }
                foreach (var property in baseline.EnumerateObject())
                {
                    ct.ThrowIfCancellationRequested();
                    if (remaining.Remove(property.Name, out var value)) Compare(property.Value, value, counts, ct);
                    else counts.Removed++;
                }
                counts.Added += remaining.Count;
                break;
            case JsonValueKind.Array:
                var common = Math.Min(baseline.GetArrayLength(), observed.GetArrayLength());
                for (var index = 0; index < common; index++) Compare(baseline[index], observed[index], counts, ct);
                counts.Added += observed.GetArrayLength() - common;
                counts.Removed += baseline.GetArrayLength() - common;
                break;
            case JsonValueKind.String:
                if (!string.Equals(baseline.GetString(), observed.GetString(), StringComparison.Ordinal)) counts.Changed++;
                break;
            case JsonValueKind.Number:
                if (!string.Equals(baseline.GetRawText(), observed.GetRawText(), StringComparison.Ordinal)) counts.Changed++;
                break;
        }
    }

    private sealed class DifferenceCounts
    {
        public int Added { get; set; }
        public int Removed { get; set; }
        public int Changed { get; set; }
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope? envelope, string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "refused", status, ct);
        return KrptDispatchResult.Refuse(Id, ValidUuid(envelope?.CorrelationId) ? envelope!.CorrelationId : string.Empty, reason, status);
    }

    private async Task EmitAsync(KrptEnvelope? envelope, string phase, string status, CancellationToken ct)
    {
        var audit = new KrptConfigDriftAudit($"krpt.config.drift.{phase}",
            ValidUuid(envelope?.CorrelationId) ? envelope!.CorrelationId : null,
            ValidUuid(envelope?.CausationId) ? envelope!.CausationId : null,
            DateTimeOffset.UtcNow, Id, status);
        try
        {
            ct.ThrowIfCancellationRequested();
            await _auditSink.PublishAsync(audit, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Configuration comparison audit delivery failed.");
        }
    }
}