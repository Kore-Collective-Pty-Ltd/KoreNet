using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw party or
/// signatory identifier, and no legal fact about the instrument - publishing a governing law,
/// signature verdict or effective date would put a legal claim KoreNet has no authority to make
/// into an IMMUTABLE_EVIDENCE record. The execution flags are emitted false because nothing in
/// this path drafted, signed, ratified, suspended or terminated anything.
/// </summary>
public sealed class KrptTreatyAuditSink(IEventPublisher publisher) : IKrptTreatyAuditSink
{
    public async Task PublishAsync(KrptTreatyAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-compliance-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-treaty",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                signedByHandler = false,
                ratifiedByHandler = false,
                broughtIntoForceByHandler = false,
                suspendedByHandler = false,
                terminatedByHandler = false,
                legalAuthorityVerified = false,
                externalAuthorityVerified = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }

        ct.ThrowIfCancellationRequested();
    }
}
