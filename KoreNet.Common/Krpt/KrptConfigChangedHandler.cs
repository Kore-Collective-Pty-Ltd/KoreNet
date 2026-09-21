using System.Text;
using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptConfigChangedEntry(
    string EntryId, string TenantId, string ConfigType, string ConfigKey,
    string ConfigValue, int Version, string Status, DateTimeOffset CreatedAt);

public sealed record KrptConfigChangedEvidence(
    KrptEnvelope Context, KrptConfigChangedEntry? Previous, KrptConfigChangedEntry Committed,
    bool PriorLookupCompleted = false);

public sealed record KrptConfigChangedAudit(
    string EventType, string CorrelationId, string? CausationId, string SourceEventId,
    string OrganizationId, string EntityId, DateTimeOffset TimestampUtc,
    string Status, string? PreviousEntryId, string CommittedEntryId);

public interface IKrptConfigChangedAuditSink
{
    Task PublishAsync(KrptConfigChangedAudit audit, CancellationToken ct);
}

public sealed class KrptConfigChangedHandler(
    KrptConfigChangedEvidence evidence, IKrptConfigChangedAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Id = "KRPT.CONFIG.CHANGED";
    public const string Source = "ConfigMapGovernanceService";
    public const int MaxValueBytes = 65536;
    private static readonly Encoding StrictUtf8 = new UTF8Encoding(false, true);

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (!ValidContext(envelope) || !SameContext(envelope, evidence.Context))
            return KrptDispatchResult.Refuse(Id, string.Empty, KrptRefusalReason.EvidenceMismatch, "INVALID_CONTEXT");
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var status = Evaluate(envelope);
        var valid = status is "CONFIGURATION_CHANGED" or "CONFIGURATION_CREATED" or "CONFIGURATION_UNCHANGED";
        var previous = evidence.Previous;
        var committed = evidence.Committed;
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(new KrptConfigChangedAudit(
                valid ? "krpt.config.changed.completed" : "krpt.config.changed.refused",
                envelope.CorrelationId, envelope.CausationId, envelope.SourceEventId!,
                envelope.OrganizationId!, envelope.EntityId!, envelope.CreatedAt, status,
                valid ? previous?.EntryId : null, valid ? committed.EntryId : string.Empty), deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Configuration change evaluation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Configuration change audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Configuration change audit delivery unconfirmed.");
        }

        if (!valid)
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, status);
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                status, changed = status == "CONFIGURATION_CHANGED", priorStateKnown = previous is not null,
                previousEntryId = previous?.EntryId, committedEntryId = committed.EntryId,
                previousVersion = previous?.Version, committedVersion = committed.Version,
                provenance = "supplied-configmap-row-comparison",
                sourceAuthenticityVerified = false,
                comparison = "JSON structural equality; object order ignored, arrays positional, numbers compared by value; no secret hashes.",
                runtimeConfigurationApplied = (bool?)null,
            }),
        };
    }

    private string Evaluate(KrptEnvelope envelope)
    {
        var committed = evidence.Committed;
        var previous = evidence.Previous;
        if (!ValidEntry(committed, envelope) || committed.Status != "active" ||
            envelope.EntityId != committed.EntryId ||
            envelope.EvidenceReferences is null || !envelope.EvidenceReferences.SequenceEqual(previous is null
                ? new[] { committed.EntryId } : new[] { previous.EntryId, committed.EntryId }))
            return "INVALID_COMMITTED_EVIDENCE";
        if (previous is null)
        {
            if (!evidence.PriorLookupCompleted || committed.Version != 1) return "PRIOR_STATE_UNAVAILABLE";
            using var created = ParseValue(committed.ConfigValue);
            return created is null ? "INVALID_CONFIG_VALUE" : "CONFIGURATION_CREATED";
        }
        if (!ValidEntry(previous, envelope) || previous.EntryId == committed.EntryId ||
            previous.ConfigType != committed.ConfigType || previous.ConfigKey != committed.ConfigKey ||
            previous.Status != "superseded" || previous.Version == int.MaxValue ||
            committed.Version != previous.Version + 1 || previous.CreatedAt > committed.CreatedAt)
            return "INVALID_PRIOR_EVIDENCE";
        using var before = ParseValue(previous.ConfigValue);
        using var after = ParseValue(committed.ConfigValue);
        if (before is null || after is null) return "INVALID_CONFIG_VALUE";
        return JsonElement.DeepEquals(before.RootElement, after.RootElement)
            ? "CONFIGURATION_UNCHANGED" : "CONFIGURATION_CHANGED";
    }

    private static JsonDocument? ParseValue(string value)
    {
        try
        {
            var document = JsonDocument.Parse(value, new JsonDocumentOptions { MaxDepth = 32 });
            if (UniqueProperties(document.RootElement)) return document;
            document.Dispose();
            return null;
        }
        catch (JsonException) { return null; }
    }

    private static bool UniqueProperties(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in element.EnumerateObject())
                if (!names.Add(property.Name) || !UniqueProperties(property.Value)) return false;
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
                if (!UniqueProperties(item)) return false;
        }
        return true;
    }

    private static bool ValidEntry(KrptConfigChangedEntry? entry, KrptEnvelope context)
    {
        if (entry is null || !Token(entry.EntryId) || entry.TenantId != context.OrganizationId ||
            string.IsNullOrWhiteSpace(entry.ConfigType) || entry.ConfigType.Length > 128 ||
            string.IsNullOrWhiteSpace(entry.ConfigKey) || entry.ConfigKey.Length > 256 ||
            entry.ConfigValue is null || entry.ConfigValue.Length > MaxValueBytes || entry.Version < 1 ||
            entry.CreatedAt == default || entry.CreatedAt.Offset != TimeSpan.Zero || entry.CreatedAt > context.CreatedAt)
            return false;
        try { return StrictUtf8.GetByteCount(entry.ConfigValue) <= MaxValueBytes; }
        catch (EncoderFallbackException) { return false; }
    }

    private static bool SameContext(KrptEnvelope actual, KrptEnvelope expected) =>
        actual.CorrelationId == expected.CorrelationId && actual.CausationId == expected.CausationId &&
        actual.KrptId == expected.KrptId && actual.IdempotencyKey == expected.IdempotencyKey &&
        actual.OrganizationId == expected.OrganizationId && actual.EntityId == expected.EntityId &&
        actual.SourceEventId == expected.SourceEventId && actual.ActorId == expected.ActorId &&
        actual.CreatedAt == expected.CreatedAt;

    private static bool ValidContext(KrptEnvelope context) =>
        context.TriggerId == Id && context.Domain == "SYSTEM" && context.Kind == KrptKind.Event &&
        context.Authorization == KrptAuthorization.Operator && context.Risk == KrptRisk.Medium &&
        context.AuditClassification == "OPERATIONAL" && context.DataClassification == "INTERNAL" &&
        context.Boundary == KrptBoundary.InternalTruth && context.Version == "1.0.0" &&
        context.SourceSystem == Source && Token(context.OrganizationId) && Token(context.EntityId) &&
        Token(context.ActorId) && Token(context.IdempotencyKey) && Uuid(context.SourceEventId) &&
        Uuid(context.CorrelationId) && Uuid(context.KrptId) &&
        (context.CausationId is null || Uuid(context.CausationId)) &&
        context.CreatedAt != default && context.CreatedAt.Offset == TimeSpan.Zero;

    private static bool Token(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');

    private static bool Uuid(string? value) => Guid.TryParseExact(value, "D", out var parsed) && parsed != Guid.Empty;
}