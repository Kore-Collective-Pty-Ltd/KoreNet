using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptLibraryAudit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string SubjectReference, string SourceSystem,
    DateTimeOffset TimestampUtc, string Status);

public interface IKrptLibraryAuditSink
{
    Task PublishAsync(KrptLibraryAudit audit, CancellationToken ct);
}

/// <summary>
/// Guards governance-domain records (LIBRARY / TRAINING / AGENT / TRIGGER / FUNCTION /
/// LOGICAPP / CONTRACT) against presenting an unsubstantiated claim as a governance fact.
///
/// These domains are the platform's own catalogue of lifecycle and drift events — a library
/// item changed, a certification is expiring, an agent's permissions drifted, a trigger or
/// function became orphaned, a logic app is unmonitored, a contract changed or needs audit.
/// A KRPT handler here cannot certify an item, grant or revoke a permission, apply an
/// override, execute a contract, or remediate anything: KoreNet.Common is a leaf project
/// with no certification authority, no RBAC writer and no deployment actuator.
///
/// Rule enforced on every emitted payload: no property may name an execution-claiming
/// fact — certification issued, permission granted, override applied, contract executed,
/// item deployed or activated. Compared as whole property names, so the handler's own
/// negative attestations (`certifiedByHandler`, `permissionGrantedByHandler`) are not
/// false hits.
/// </summary>
public static class KrptLibraryEvidence
{
    private static readonly HashSet<string> ExecutionClaimingNames = new(StringComparer.OrdinalIgnoreCase)
    {
        "certified", "certificationissued", "certification_issued", "recertified",
        "granted", "permissiongranted", "permission_granted", "revoked", "permissioned",
        "executed", "executedby", "executed_by", "applied", "overrideapplied",
        "override_applied", "contractexecuted", "contract_executed",
        "deployed", "activated", "deactivated", "remediated", "approved",
        "suspended", "archived", "deprecated",
    };

    /// <summary>
    /// Fail-closed: throws when a payload names an execution-claiming property. Nothing in
    /// the envelope substantiates that a certification, grant, override or remediation was
    /// performed, so none may be republished as KoreNet's own.
    /// </summary>
    public static void AssertMakesNoExecutionClaim(string? payload, string triggerId)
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
                $"Refusing to emit a governance record for '{triggerId}': the payload is not valid " +
                $"JSON ({ex.Message}), so it cannot be checked for an execution claim.");
        }

        using (document)
        {
            if (FindClaimingName(document.RootElement) is { } claimed)
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a governance record for '{triggerId}': the payload names " +
                    $"'{claimed}', which asserts a certification, grant, override or execution this " +
                    "handler has not performed. Record that the event was reported and by which " +
                    "source system instead.");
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
                    if (ExecutionClaimingNames.Contains(property.Name))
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
/// Shared behaviour for the governance meta-domains. Abstract so it declares no canonical
/// identity; each trigger gets a concrete handler in KrptLibraryTriggerHandlers.
///
/// These RECORD that some system reported a governance event — a catalogue change, a
/// training gap, a permission drift, an orphaned trigger, an unmonitored logic app, a
/// contract change — and nothing more. No handler here certifies a library item, trains
/// anyone, grants or revokes a permission, repairs an orphan, monitors a logic app,
/// executes a contract or applies an override: KoreNet.Common can establish none of that.
///
/// The domain is derived from the trigger id itself (`KRPT.&lt;DOMAIN&gt;.&lt;NAME&gt;`), so the
/// concrete handlers — which span LIBRARY, TRAINING, AGENT, TRIGGER, FUNCTION, LOGICAPP
/// and CONTRACT — are each checked against their own registered spec rather than a single
/// hard-coded domain.
///
/// None of them actuate: a handler accepts only <see cref="KrptExecutionMode.Validate"/>,
/// so KRPT.LIBRARY.EMERGENCY_OVERRIDE records that an override was <em>reported</em> and
/// never applies one.
/// </summary>
public abstract class KrptLibraryHandlerBase(
    KrptTriggerRegistry registry, IKrptLibraryAuditSink auditSink) : IKrptTriggerHandler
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
        // No KRPT handler actuates. A governance record honours Validate only; any request
        // to Observe or execute is refused so no caller believes a certification, grant or
        // remediation was carried out by a process that performs none.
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
            // An unsourced governance claim is indistinguishable from one this process invented.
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
            // The only fact established here is who said it, not that what they said is true.
            reportedBy = envelope.SourceSystem,
            // Negative attestations: nothing this handler cannot do has been done.
            certifiedByHandler = false,
            permissionGrantedByHandler = false,
            permissionRevokedByHandler = false,
            overrideAppliedByHandler = false,
            contractExecutedByHandler = false,
            deployedByHandler = false,
            remediationAppliedByHandler = false,
            trainingCompletedByHandler = false,
            recertifiedByHandler = false,
            monitoredByHandler = false,
            financialStateChanged = false,
            externalAuthorityVerified = false,
        });
        Guard(detail, envelope);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? subject, CancellationToken ct)
    {
        var audit = new KrptLibraryAudit(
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
            throw new OperationCanceledException("Governance record cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("governance audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Governance audit delivery unconfirmed.");
        }
    }

    /// <summary>Applied to both payloads, so neither the result nor the bus can carry a claim.</summary>
    private void Guard(string payload, KrptEnvelope envelope)
    {
        KrptLibraryEvidence.AssertMakesNoExecutionClaim(payload, TriggerId);
        KrptPii.AssertNoRawSubject(payload, envelope);
        KrptChainEvidence.AssertMakesNoAnchorClaim(payload, TriggerId);
    }

    /// <summary>`KRPT.LIBRARY.ITEM_CHANGED` -> `krpt.library.item_changed.completed`.</summary>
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
