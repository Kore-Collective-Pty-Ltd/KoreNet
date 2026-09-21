using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a `participantReference` pseudonym plus `referenceShape`, and never a
/// licence, an authorization status, a netted figure or an account identifier, so a bus consumer
/// cannot mistake a reported clearing event for a cleared obligation - or mistake KoreNet for a
/// licensed clearing house. The domain invariant is that ACB "must not represent itself as a
/// licensed clearing house absent verified jurisdictional authorization"; a status-shaped payload
/// published here would be exactly that representation, restated in KoreNet's own voice.
///
/// Refusals route to korenet-compliance-errors rather than a settlement topic: an ACB record that
/// cannot be attributed to a source system is a governance failure about who is claiming to clear,
/// not a settlement fault.
/// </summary>
public sealed class KrptAcbAuditSink(IEventPublisher publisher) : IKrptAcbAuditSink
{
    public async Task PublishAsync(KrptAcbAudit audit, CancellationToken ct)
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
                source = "krpt-acb",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                participantReference = audit.ParticipantReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "REGULATED",
                dataClassification = "RESTRICTED",
                clearingHouseLicenceVerifiedByHandler = false,
                regulatoryAuthorizationVerifiedByHandler = false,
                jurisdictionalAuthorizationVerifiedByHandler = false,
                participantStandingVerifiedByHandler = false,
                participantAdmittedByHandler = false,
                participantSuspendedByHandler = false,
                clearedByHandler = false,
                nettedByHandler = false,
                settledByHandler = false,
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
