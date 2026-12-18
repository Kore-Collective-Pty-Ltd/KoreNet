using System.Text.Json;

namespace KoreNet.Common.Krpt;

public sealed record KrptBlock07Audit(
    string EventType, string CorrelationId, string? CausationId, string TriggerId,
    string OrganizationId, string RecordReference, string ReferenceShape,
    int EvidenceReferenceCount, DateTimeOffset TimestampUtc, string Status);

public interface IKrptBlock07AuditSink
{
    Task PublishAsync(KrptBlock07Audit audit, CancellationToken ct);
}

/// <summary>
/// Shared behaviour for the BLOCK07 domain - the append-only historical / extinguishment
/// register described in the canonical catalog ("Append-only. No physical erasure."). Abstract
/// so it declares no canonical identity; each trigger gets a concrete handler below.
///
/// These RECORD an observation about a register record made somewhere else. No handler here
/// creates, commits, seals or verifies a register entry: KoreNet.Common is a leaf project with
/// no register, no chain and no RPC. The domain's own invariant says a record carries a `hash`
/// and an `auditChain`, which is exactly the vocabulary that let a local HMAC digest live in a
/// field called `tx_hash` elsewhere in this repository and pass for a real anchor for months.
/// So every payload is run through <see cref="KrptChainEvidence.AssertMakesNoAnchorClaim"/>
/// before it leaves the handler, and the reference is published by shape, never as a proof.
/// </summary>
public abstract class KrptBlock07HandlerBase(
    KrptTriggerRegistry registry, IKrptBlock07AuditSink auditSink) : IKrptTriggerHandler
{
    public const string Domain = "BLOCK07";

    public abstract string TriggerId { get; }

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        var triggerId = TriggerId;

        if (!registry.TryGet(triggerId, out var spec) || spec.Domain != Domain)
            return KrptDispatchResult.Refuse(triggerId, string.Empty, KrptRefusalReason.UnknownTrigger,
                "NOT_A_BLOCK07_TRIGGER");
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

        var recordReference = envelope.EntityId;
        var status =
            string.IsNullOrEmpty(recordReference) ? "RECORD_REFERENCE_MISSING"
            : string.IsNullOrEmpty(envelope.OrganizationId) ? "TENANT_MISSING"
            // An unsourced register claim is indistinguishable from one this process invented.
            : string.IsNullOrEmpty(envelope.SourceSystem) ? "SOURCE_SYSTEM_MISSING"
            // The catalog classifies this domain IMMUTABLE_EVIDENCE and its invariant requires
            // the record to carry legalBasis and settlementEvidence. An observation citing no
            // evidence reference cannot be filed as immutable evidence of anything.
            : envelope.EvidenceReferences.Count == 0 ? "EVIDENCE_REFERENCE_MISSING"
            : "BLOCK07_RECORD_OBSERVATION_RECORDED";
        var accepted = status == "BLOCK07_RECORD_OBSERVATION_RECORDED";
        var shape = KrptChainEvidence.DescribeShape(recordReference);

        await PublishAsync(envelope, accepted, status, recordReference, shape, ct);

        if (!accepted)
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                KrptRefusalReason.EvidenceMismatch, status);

        var detail = JsonSerializer.Serialize(new
        {
            status,
            domain = Domain,
            recordReference,
            referenceShape = shape,
            sourceSystem = envelope.SourceSystem,
            evidenceReferenceCount = envelope.EvidenceReferences.Count,
            declaredMode = spec.Mode.ToString(),
            authorization = spec.Authorization.ToString(),
            registerAppendedByHandler = false,
            recordSealedByHandler = false,
            onChainVerified = false,
            externalAuthorityVerified = false,
            financialStateChanged = false,
        });
        KrptChainEvidence.AssertMakesNoAnchorClaim(detail, triggerId);
        return KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail };
    }

    private async Task PublishAsync(KrptEnvelope envelope, bool accepted, string status,
        string? recordReference, string shape, CancellationToken ct)
    {
        var audit = new KrptBlock07Audit(
            EventName(accepted ? "completed" : "refused"), envelope.CorrelationId, envelope.CausationId,
            TriggerId, envelope.OrganizationId ?? string.Empty, recordReference ?? string.Empty, shape,
            envelope.EvidenceReferences.Count, DateTimeOffset.UtcNow, status);
        KrptChainEvidence.AssertMakesNoAnchorClaim(JsonSerializer.Serialize(audit), TriggerId);

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(KrptAuditDelivery.Bound);
        try
        {
            await auditSink.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Block07 record observation cancelled.", ct);
        }
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(deadline.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("Block07 audit delivery");
        }
        catch (Exception)
        {
            throw new InvalidOperationException("Block07 audit delivery unconfirmed.");
        }
    }

    /// <summary>`KRPT.BLOCK07.SEAL_RECORD` -> `krpt.block07.seal_record.completed`.</summary>
    private string EventName(string outcome) =>
        string.Concat("krpt.block07.", TriggerId.AsSpan("KRPT.BLOCK07.".Length), ".", outcome).ToLowerInvariant();

    private static bool MatchesSpec(KrptEnvelope envelope, KrptTriggerSpec spec) =>
        envelope.Domain == spec.Domain &&
        envelope.Kind == spec.Kind &&
        envelope.Risk == spec.Risk &&
        envelope.Authorization == spec.Authorization &&
        envelope.Boundary == spec.Boundary &&
        envelope.AuditClassification == spec.AuditClassification &&
        envelope.DataClassification == spec.DataClassification;
}
