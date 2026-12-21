using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptKeyLifecycleAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string ReferenceShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptKeyLifecycleAuditSink
{
    Task PublishAsync(KrptKeyLifecycleAudit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the four CRYPTO key-lifecycle triggers. Abstract so it declares no
/// canonical identity; each trigger gets a concrete handler in KrptKeyLifecycleTriggerHandlers.
///
/// All four are CRITICAL. KEY_CREATE declares APPROVAL_REQUIRED under MAKER_CHECKER; KEY_ROTATE,
/// KEY_REVOKE and SIGN declare CONTROLLED_EXECUTION. None declares VALIDATE, so every one of them
/// refuses the mode it declares. KRPT.CRYPTO.VERIFY and KRPT.CRYPTO.SIGNATURE_FAILURE are handled
/// separately, and so is KRPT.CRYPTO.HSM_FAILURE - which has no handler anywhere.
///
/// That absence is an evidence gap, not an unreachability fact. HSM_FAILURE is an ALERT, and the
/// dispatcher refuses OBSERVE only when the envelope carries it, so a handler would be reached
/// under a caller-selected VALIDATE. KRPT.CRYPTO.SIGNATURE_FAILURE is ALERT + OBSERVE in this
/// same domain and does have one. What HSM_FAILURE lacks is a producer: nothing emits it, and the
/// catalog gives it no event source and no required evidence, where SIGNATURE_FAILURE specifies
/// both and refuses any terminal audit it did not observe itself. Until a producer exists, the
/// only caller a handler could serve is one asserting a failure it cannot evidence.
///
/// Two hazards are specific to this domain. The first is a cryptographic claim: a record saying a
/// key was rotated, revoked, or that a payload was signed, is what a later reader would treat as
/// proof the operation happened - and nothing in this path holds a key or performs a signature.
/// The second is key material itself. This handler emits a pseudonymous key reference and never
/// the key, so a SECURITY-classified audit trail cannot become the disclosure.
/// </summary>
public abstract class KrptKeyLifecycleHandlerBase(
    KrptTriggerRegistry registry, IKrptKeyLifecycleAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "CRYPTO";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_CRYPTO_TRIGGER");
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

        var subject = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(subject) ? "KEY_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // Which HSM or service observed the key event is the whole of its weight; unsourced, a
            // revocation record cannot be told apart from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "KEY_LIFECYCLE_EVENT_RECORDED";
        var accepted = status == "KEY_LIFECYCLE_EVENT_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            keyReference = KrptPii.Reference(subject),
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptChainEvidence.DescribeShape).ToArray(),
            keyCreatedByHandler = false,
            keyRotatedByHandler = false,
            keyRevokedByHandler = false,
            signatureProducedByHandler = false,
            keyMaterialAccessed = false,
            hsmAttestationVerified = false,
            externalAuthorityVerified = false,
        });
        AssertNoRawSubject(detail, envelope);
        AssertReportsNoMeasuredFigure(detail, triggerId);
        KrptPii.AssertNoRawSubject(detail, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string shape, CancellationToken ct)
    {
        var audit = new KrptKeyLifecycleAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(envelope.EntityId), shape, DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        AssertNoRawSubject(serialized, envelope);
        AssertReportsNoMeasuredFigure(serialized, TriggerId);
        KrptPii.AssertNoRawSubject(serialized, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(serialized, TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Key-lifecycle observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Key-lifecycle audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Key-lifecycle audit delivery unconfirmed.");
        }
    }

    /// <summary>
    /// Fail-closed: throws when a raw key or operator identifier survives into a payload. Only the
    /// <see cref="KrptPii.Reference"/> pseudonym may be emitted.
    ///
    /// Separate from <see cref="KrptPii.AssertNoRawSubject"/>, which engages only for
    /// dataClassification PII; this domain is RESTRICTED, yet naming the key an estate signs with
    /// is exactly what a SECURITY audit trail must not carry.
    /// </summary>
    public static void AssertNoRawSubject(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var (field, value) in Subjects(envelope))
        {
            if (value is { } subject && subject.Length >= KrptPii.MinimumSubjectLength &&
                payload.Contains(subject, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a key-lifecycle audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}'. Publish KrptPii.Reference({field}) instead.");
            }
        }
    }

    /// <summary>
    /// Fail-closed: throws when a payload asserts a cryptographic operation this process did not
    /// perform, names key material, or reports a figure it did not measure. Rejecting
    /// <see cref="JsonValueKind.Number"/> outright matters because a digit-matching regex also
    /// matches the digits inside a timestamp - and a key length is just a number.
    /// </summary>
    public static void AssertReportsNoMeasuredFigure(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        using var document = JsonDocument.Parse(payload);
        Inspect(document.RootElement, triggerId);
    }

    private static readonly HashSet<string> CryptoMeasurementNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "keylength", "keysize", "bits", "rotationdays", "signaturecount", "keycount",
        "entropybits", "validitydays",
    };

    private static readonly HashSet<string> CryptoClaimNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "keycreated", "keyrotated", "keyrevoked", "signed", "signaturevalid", "signatureverified",
        "keyactive", "keydestroyed", "hsmattested", "attestationvalid", "certificateissued",
    };

    /// <summary>
    /// Names that would carry the secret itself. Distinct from a claim: a claim is a false
    /// assertion, whereas one of these is a disclosure, and no audit path should be able to make
    /// one even by accident.
    /// </summary>
    private static readonly HashSet<string> KeyMaterialNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "privatekey", "secretkey", "keymaterial", "seed", "passphrase", "mnemonic",
        "signaturevalue", "sharedsecret",
    };

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Number:
                throw new InvalidOperationException(
                    $"Refusing to emit a key-lifecycle record for '{triggerId}': the payload carries a " +
                    "numeric value. Nothing in the envelope substantiates a key length, an entropy " +
                    "figure or a signature count, so none may be republished as KoreNet's own.");
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if (KeyMaterialNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a key-lifecycle record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which would place key material in a SECURITY audit trail. " +
                            "Publish a key reference; never the key.");
                    }

                    if (CryptoClaimNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a key-lifecycle record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a cryptographic operation nothing in this " +
                            "path performed. This handler holds no key and produces no signature.");
                    }

                    if (CryptoMeasurementNames.Contains(property.Name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a key-lifecycle record for '{triggerId}': the payload names " +
                            $"'{property.Name}', which asserts a figure this handler has not measured. " +
                            "Record that a figure was reported, and by which source system.");
                    }

                    Inspect(property.Value, triggerId);
                }

                break;
            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    Inspect(item, triggerId);
                }

                break;
        }
    }

    private static IEnumerable<(string Field, string? Value)> Subjects(KrptEnvelope envelope) =>
    [
        (nameof(envelope.EntityId), envelope.EntityId),
        (nameof(envelope.ActorId), envelope.ActorId),
    ];

    /// <summary>`KRPT.CRYPTO.KEY_ROTATE` -> `krpt.crypto.key_rotate.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.crypto.", TriggerId.AsSpan("KRPT.CRYPTO.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
