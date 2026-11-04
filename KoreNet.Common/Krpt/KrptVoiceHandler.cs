using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptVoiceAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptVoiceAuditSink
{
    Task PublishAsync(KrptVoiceAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards VOICE-domain records against presenting an unsubstantiated claim as a
/// communications fact.
///
/// The VOICE domain describes voice-communication governance events. A KRPT handler here
/// cannot place a call, verify a speaker, record audio, transcribe a conversation or
/// authenticate a participant: KoreNet.Common is a leaf project with no telephony
/// connector, no speech service and no identity proofing.
///
/// Rule enforced on every emitted payload: no property may name a communications-claiming
/// fact — a call placed, answered or completed, a transcript produced, a speaker verified
/// or a recording taken. Compared as whole property names, so the handler's own negative
/// attestations (`callPlacedByHandler`, `transcribedByHandler`) are not false hits.
/// </summary>
public static class KrptVoiceEvidence
{
    private static readonly HashSet<string> CommunicationsClaimingNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "recorded", "recording", "transcribed", "transcript", "transcription",
        "authenticated", "verified", "speakerverified", "speaker_verified",
        "completed", "callcompleted", "call_completed", "answered", "connected",
        "placed", "callplaced", "call_placed", "dialed", "dialled",
        "spoken", "heard", "listened", "monitored",
    };

    /// <summary>
    /// Fail-closed: throws when a payload names a communications-claiming property. Nothing
    /// in the envelope substantiates that a call, transcript or verification occurred, so
    /// none may be republished as KoreNet's own.
    /// </summary>
    public static void AssertMakesNoCommunicationsClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(payload);
        }
        catch (JsonException ex)
        {
            throw new InvalidOperationException(
                $"Refusing to emit a voice record for '{triggerId}': the payload is not valid " +
                $"JSON ({ex.Message}), so it cannot be checked for a communications claim.");
        }

        using (document)
        {
            if (FindClaimingName(document.RootElement) is { } claimed)
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a voice record for '{triggerId}': the payload names " +
                    $"'{claimed}', which asserts a call, transcript or verification this handler " +
                    "has not performed. Record that the event was reported and by which source " +
                    "system instead.");
            }
        }
    }

    private static string? FindClaimingName(JsonElement element)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (CommunicationsClaimingNames.Contains(property.Name))
                    {
                        return property.Name;
                    }

                    if (FindClaimingName(property.Value) is { } nested)
                    {
                        return nested;
                    }
                }

                return null;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    if (FindClaimingName(item) is { } nested)
                    {
                        return nested;
                    }
                }

                return null;
            default:
                return null;
        }
    }
}

/// <summary>
/// Shared behaviour for the VOICE domain. Abstract so it declares no canonical identity;
/// each trigger gets a concrete handler discovered by <see cref="KrptVoiceRegistration"/>.
///
/// These RECORD that some system reported a voice-communications event, and nothing more.
/// No handler here places a call, records audio, transcribes speech, verifies a speaker
/// or authenticates a participant: KoreNet.Common can establish none of that. The
/// canonical catalog defines the trigger identities; absent a registered spec every
/// dispatch is refused as unknown.
///
/// None of them actuate: a handler accepts only <see cref="KrptExecutionMode.Validate"/>.
/// </summary>
public abstract class KrptVoiceHandlerBase(
    KrptTriggerRegistry registry, IKrptVoiceAuditSink auditSink) : IKrptTriggerHandler
{
    public abstract string TriggerId { get; }

    /// <summary>The domain segment of this trigger's canonical id (`KRPT.&lt;DOMAIN&gt;.…`).</summary>
    private string Domain => TriggerId.Split('.') is { Length: >= 3 } parts ? parts[1] : string.Empty;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "UNKNOWN_OR_WRONG_DOMAIN");
        if (envelope.TriggerId != triggerId)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.EvidenceMismatch,
                "TRIGGER_MISMATCH");
        if (!MatchesSpec(envelope, spec))
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "INVALID_METADATA");
        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized,
                "UNSUPPORTED_MODE");

        var subject = envelope.EntityId ?? envelope.KoreId ?? envelope.ActorId;
        var status =
            string.IsNullOrEmpty(subject) ? "SUBJECT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : $"{Domain}_EVENT_RECORDED";
        var accepted = status.EndsWith("_EVENT_RECORDED", StringComparison.Ordinal);

        await PublishAsync(envelope, accepted, status, subject, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = KrptPii.Reference(subject),
            reportedBy = envelope.SourceSystem,
            callPlacedByHandler = false,
            recordedByHandler = false,
            transcribedByHandler = false,
            speakerVerifiedByHandler = false,
            participantAuthenticatedByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, CancellationToken ct)
    {
        var audit = new KrptVoiceAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, KrptPii.Reference(subject),
            envelope.SourceSystem ?? string.Empty, DateTimeOffset.UtcNow, status);
        Guard(JsonSerializer.Serialize(audit), envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Voice record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("voice audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Voice audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptVoiceEvidence.AssertMakesNoCommunicationsClaim(payload, TriggerId);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.VOICE.CALL_RECEIVED` -> `krpt.voice.call_received.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.", TriggerId.AsSpan(5), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
