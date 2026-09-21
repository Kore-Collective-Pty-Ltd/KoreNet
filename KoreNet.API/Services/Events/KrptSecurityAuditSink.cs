using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries `subjectReference` (a pseudonym) + `subjectShape`, never the subject itself:
/// a SECURITY subject is a token, key id or session id, and a bus topic is read by every consumer
/// subscribed to it, so echoing one would re-publish a working credential.
///
/// No field here names an enforcement action. `securityActionTakenByHandler` is emitted false
/// because nothing in this path blocked, revoked, terminated or quarantined anything, and
/// `externalAuthorityVerified` is false because nothing confirmed the report with a key store,
/// an IdP or a firewall. A consumer that treats this as "handled" would stop responding to a
/// live intrusion.
/// </summary>
public sealed class KrptSecurityAuditSink(IEventPublisher publisher) : IKrptSecurityAuditSink
{
    public async Task PublishAsync(KrptSecurityAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(refused ? "korenet-vault-errors" : "sentinel-events", new
            {
                eventType = audit.EventType,
                correlationId = audit.CorrelationId,
                causationId = audit.CausationId,
                timestampUtc = audit.TimestampUtc,
                source = "krpt-security",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                subjectShape = audit.SubjectShape,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "SECURITY",
                dataClassification = "RESTRICTED",
                securityActionTakenByHandler = false,
                externalAuthorityVerified = false,
                financialStateChanged = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
