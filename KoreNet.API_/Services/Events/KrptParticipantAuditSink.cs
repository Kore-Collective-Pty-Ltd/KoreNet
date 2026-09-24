using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a pseudonymous `participantReference` plus its shape, never the raw
/// institution or person identifier, and no figure at all - a number here would read as a risk
/// score or credit limit KoreNet had assessed. The review flags are emitted false because nothing
/// in this path performed due diligence, legal review, technical review or screening.
/// </summary>
public sealed class KrptParticipantAuditSink(IEventPublisher publisher) : IKrptParticipantAuditSink
{
    public async Task PublishAsync(KrptParticipantAudit audit, CancellationToken ct)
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
                source = "krpt-participant",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                participantReference = audit.ParticipantReference,
                referenceShape = audit.ReferenceShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "IMMUTABLE_EVIDENCE",
                dataClassification = "RESTRICTED",
                participantOnboardedByHandler = false,
                participantSuspendedByHandler = false,
                participantOffboardedByHandler = false,
                dueDiligenceCompleted = false,
                legalReviewCompleted = false,
                technicalReviewCompleted = false,
                sanctionsScreened = false,
                financialStateChanged = false,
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
