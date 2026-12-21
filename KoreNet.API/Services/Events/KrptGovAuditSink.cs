using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `subjectReference` plus its shape, never the raw voter or
/// delegate identifier, and no tally or authority claim - an IMMUTABLE_EVIDENCE record asserting
/// someone gained authority could later be read as the grant itself. The execution flags are
/// emitted false because nothing in this path proposed, voted, delegated, revoked or stopped
/// anything.
/// </summary>
public sealed class KrptGovAuditSink(IEventPublisher publisher) : IKrptGovAuditSink
{
    public async Task PublishAsync(KrptGovAudit audit, CancellationToken ct)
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
                source = "krpt-gov",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "INTERNAL",
                proposalRaisedByHandler = false,
                voteCastByHandler = false,
                decisionReachedByHandler = false,
                authorityDelegatedByHandler = false,
                authorityRevokedByHandler = false,
                emergencyActionTakenByHandler = false,
                authorityEscalated = false,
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
