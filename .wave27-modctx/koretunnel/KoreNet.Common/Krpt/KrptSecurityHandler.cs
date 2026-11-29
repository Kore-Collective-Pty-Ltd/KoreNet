using System.Text.Json;
using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Security audit record. Carries a PSEUDONYM and a SHAPE for the subject, never the subject
/// itself: a SECURITY payload is exactly where the raw token, key id or credential lives.
/// </summary>
public sealed record KrptSecurityAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string SubjectShape,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptSecurityAuditSink
{
    Task PublishAsync(KrptSecurityAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards SECURITY observations against two distinct failures.
///
/// The first is FABRICATED ENFORCEMENT. "The threat was blocked" and "a threat was reported"
/// read almost identically in an audit trail, and only one of them is true here: KoreNet.Common
/// is a leaf project with no firewall, no key store and no session registry, so no handler in
/// this file blocks, revokes, terminates, quarantines or verifies anything. A responder who
/// believes an intrusion was contained because an audit said "blocked" stops responding.
///
/// The second is DISCLOSURE. <see cref="KrptPii.AssertNoRawSubject"/> only engages when
/// dataClassification is PII; the SECURITY domain declares RESTRICTED, so that guard is inert
/// here - while the values SECURITY carries (bearer tokens, key identifiers, session ids) are
/// more dangerous to echo than most PII, because echoing a live credential into an audit topic
/// re-publishes a working secret to every consumer of that topic.
/// </summary>
public static partial class KrptSecurityEvidence
{
    /// <summary>Shortest value worth scanning for; below this a match is coincidence, not disclosure.</summary>
    internal const int MinimumSecretLength = 8;

    private const string DomainSeparator = "korenet.krpt.security.v1|";

    /// <summary>
    /// Property names asserting an enforcement action or a verification this handler has not
    /// performed. Matched as whole normalized NAMES, never as substrings: a substring test also
    /// matches the envelope's own "domain":"SECURITY" and the deliberate negative assertions
    /// below, so it would reject correct payloads and teach callers to route around the guard.
    /// </summary>
    private static readonly HashSet<string> ActionClaimingNames = new(StringComparer.Ordinal)
    {
        "blocked", "threatblocked", "attackblocked",
        "revoked", "keyrevoked", "credentialrevoked", "accessrevoked",
        "terminated", "sessionterminated",
        "quarantined", "actorquarantined",
        "isolated", "hostisolated",
        "verified", "signatureverified", "signaturevalid", "identityverified",
        "rotated", "keyrotated", "credentialrotated",
        "remediated", "mitigated", "contained", "neutralized", "prevented", "enforced",
    };

    /// <summary>
    /// Flags a handler emits to state what it did NOT do. Present as false is the whole point;
    /// present as true is the same lie the banned names above would tell, so it is refused too.
    /// </summary>
    private static readonly HashSet<string> MustRemainFalse = new(StringComparer.Ordinal)
    {
        "securityactiontakenbyhandler", "externalauthorityverified", "financialstatechanged",
    };

    [GeneratedRegex(@"^[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}$")]
    private static partial Regex BearerTokenShape { get; }

    [GeneratedRegex(@"^(0x)?[0-9a-fA-F]{32,}$")]
    private static partial Regex KeyMaterialShape { get; }

    [GeneratedRegex(@"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")]
    private static partial Regex IdentifierShape { get; }

    /// <summary>
    /// Describes a subject by SHAPE. Shape is not identity and not validity: a revoked token and
    /// a live one are shaped identically, which is why the shape may be published and the value
    /// may not.
    /// </summary>
    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : BearerTokenShape.IsMatch(value) ? "bearer-token-shaped-unverified"
        : KeyMaterialShape.IsMatch(value) ? "key-material-shaped-unverified"
        : IdentifierShape.IsMatch(value) ? "identifier-shaped-unverified"
        : "other";

    /// <summary>
    /// Stable pseudonym for a security subject, so audits correlate without disclosing. Uses its
    /// own domain separator so a security pseudonym cannot be joined against a PII one.
    ///
    /// This is correlation, not confidentiality: a digest of a low-entropy subject is recoverable
    /// by enumeration. The control that protects the credential is never emitting it.
    /// </summary>
    public static string Reference(string? value)
    {
        if (string.IsNullOrEmpty(value))
        {
            return string.Empty;
        }

        var digest = System.Security.Cryptography.SHA256.HashData(
            System.Text.Encoding.UTF8.GetBytes(DomainSeparator + value));
        return "sec:" + Convert.ToHexString(digest)[..16].ToLowerInvariant();
    }

    /// <summary>
    /// Fail-closed: throws when a payload names an enforcement action or verification fact this
    /// handler has not performed, or flips one of the negative assertions to true.
    /// </summary>
    public static void AssertClaimsNoSecurityAction(string? payload, string triggerId)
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
            // An unparseable payload cannot be inspected, and a guard that waves through what it
            // cannot read is not a guard.
            throw new InvalidOperationException(
                $"Refusing to emit a security observation for '{triggerId}': the payload is not " +
                $"valid JSON and its claims cannot be inspected ({ex.Message}).");
        }

        using (document)
        {
            Inspect(document.RootElement, triggerId);
        }
    }

    private static void Inspect(JsonElement element, string triggerId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    var name = Normalize(property.Name);
                    if (ActionClaimingNames.Contains(name))
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a security observation for '{triggerId}': the payload " +
                            $"names '{property.Name}', which asserts an enforcement action or " +
                            "verification this handler has not performed. This handler records that " +
                            "an event was REPORTED; publish the report with " +
                            "securityActionTakenByHandler=false instead.");
                    }

                    if (MustRemainFalse.Contains(name) && property.Value.ValueKind == JsonValueKind.True)
                    {
                        throw new InvalidOperationException(
                            $"Refusing to emit a security observation for '{triggerId}': " +
                            $"'{property.Name}' is true, but this handler took no security action " +
                            "and confirmed nothing with an external authority.");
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

    /// <summary>
    /// Fail-closed: throws when a raw credential, token, key identifier or actor identifier from
    /// the envelope survives into <paramref name="payload"/>.
    ///
    /// Deliberately independent of dataClassification. SECURITY is RESTRICTED rather than PII, so
    /// keying this off the classification the way the PII guard does would disable it exactly
    /// where the payload is most likely to hold a working secret.
    /// </summary>
    public static void AssertNoRawSecret(string? payload, KrptEnvelope envelope)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var (field, value) in Secrets(envelope))
        {
            if (value is { } secret && secret.Length >= MinimumSecretLength &&
                payload.Contains(secret, StringComparison.Ordinal))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a security audit for '{envelope.TriggerId}': the payload " +
                    $"contains the raw value of '{field}', which may be a live credential. Publish " +
                    $"KrptSecurityEvidence.Reference({field}) and its shape instead.");
            }
        }
    }

    /// <summary>
    /// The subject-bearing fields. OrganizationId is excluded deliberately: it is the tenant the
    /// audit must be routed and filtered by, not a secret, and suppressing it would make security
    /// events untriageable.
    /// </summary>
    private static IEnumerable<(string Field, string? Value)> Secrets(KrptEnvelope envelope)
    {
        yield return (nameof(envelope.EntityId), envelope.EntityId);
        yield return (nameof(envelope.ActorId), envelope.ActorId);
        yield return (nameof(envelope.KoreId), envelope.KoreId);
        foreach (var reference in envelope.ExternalSystemReferences)
        {
            yield return (nameof(envelope.ExternalSystemReferences), reference);
        }

        foreach (var reference in envelope.EvidenceReferences)
        {
            yield return (nameof(envelope.EvidenceReferences), reference);
        }
    }

    private static string Normalize(string name)
    {
        Span<char> buffer = stackalloc char[name.Length];
        var length = 0;
        foreach (var c in name)
        {
            if (c is '_' or '-')
            {
                continue;
            }

            buffer[length++] = char.ToLowerInvariant(c);
        }

        return new string(buffer[..length]);
    }
}

/// <summary>
/// Shared behaviour for the SECURITY domain. Abstract so it declares no canonical identity; each
/// trigger gets a concrete handler in KrptSecurityTriggerHandlers.
///
/// These handlers RECORD that a security event was reported by something else, and nothing more.
/// They do not detect, correlate, confirm or respond. Every result carries
/// securityActionTakenByHandler=false and externalAuthorityVerified=false.
///
/// None of them actuate, including the ones the catalog declares as aggressive commands.
/// KEY_ROTATION is CONTROLLED_EXECUTION and ISOLATE is EMERGENCY_STOP; both accept only
/// <see cref="KrptExecutionMode.Validate"/>, so the ISOLATE handler records that an isolation was
/// requested and isolates nothing, and the KEY_ROTATION handler rotates no key. A handler that
/// quietly honoured its declared mode would be a network-severing kill switch reachable by
/// anything that can post an envelope - ISOLATE and KEY_ROTATION are only OPERATOR-authorized, so
/// the dispatcher's approval gate does not stop them either. The refusal here is the only control.
/// </summary>
public abstract class KrptSecurityHandlerBase(
    KrptTriggerRegistry registry, IKrptSecurityAuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "SECURITY";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_SECURITY_TRIGGER");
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
            string.IsNullOrEmpty(subject) ? "SECURITY_SUBJECT_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced security claim is indistinguishable from one this process invented,
            // and an invented intrusion report costs a real response.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            : "SECURITY_EVENT_RECORDED";
        var accepted = status == "SECURITY_EVENT_RECORDED";
        var reference = KrptSecurityEvidence.Reference(subject);
        var shape = KrptSecurityEvidence.DescribeShape(subject);

        await PublishAsync(envelope, accepted, status, reference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            subjectReference = reference,
            subjectShape = shape,
            sourceSystem = envelope.SourceSystem,
            // Shapes and a count only. Echoing the references would put a token-shaped string in
            // an accepted payload, which both discloses it and presents it as a confirmed finding.
            externalReferenceShapes = envelope.ExternalSystemReferences
                .Select(KrptSecurityEvidence.DescribeShape).ToArray(),
            evidenceReferenceCount = envelope.EvidenceReferences.Count,
            securityActionTakenByHandler = false,
            externalAuthorityVerified = false,
            financialStateChanged = false,
        });
        KrptSecurityEvidence.AssertClaimsNoSecurityAction(detail, triggerId);
        KrptSecurityEvidence.AssertNoRawSecret(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string reference, string shape, CancellationToken ct)
    {
        var audit = new KrptSecurityAudit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, reference, shape,
            DateTimeOffset.UtcNow, status);
        var serialized = JsonSerializer.Serialize(audit);
        KrptSecurityEvidence.AssertClaimsNoSecurityAction(serialized, TriggerId);
        KrptSecurityEvidence.AssertNoRawSecret(serialized, envelope);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Security observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Security audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Security audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.SECURITY.AUTH_FAILURE` -> `krpt.security.auth_failure.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.security.", TriggerId.AsSpan("KRPT.SECURITY.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
