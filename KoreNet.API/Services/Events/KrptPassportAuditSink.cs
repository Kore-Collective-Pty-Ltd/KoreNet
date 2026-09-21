using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes PASSPORT observations to the bus. Every trigger is auditClassification REGULATED over
/// PII, so refusals go to the compliance topic without exception - an entry in a person's travel
/// document history that cannot say which authority's system produced it is a compliance signal,
/// not a plumbing fault.
///
/// The four LEGAL_AUTHORITY triggers are CRITICAL; APPLICATION and IDENTITY_VERIFY are HIGH. The
/// payload carries only the pseudonymised reference and restates documentIssuedByHandler=false and
/// documentRevokedByHandler=false, so no consumer can read krpt.passport.issue.completed as a
/// document having been issued, or krpt.passport.revoke.completed as one having been withdrawn.
/// </summary>
public sealed class KrptPassportAuditSink(IEventPublisher publisher) : IKrptPassportAuditSink
{
    private static readonly HashSet<string> LegalAuthorityTriggers = new(StringComparer.Ordinal)
    {
        KrptPassportApproveHandler.Id,
        KrptPassportIssueHandler.Id,
        KrptPassportRevokeHandler.Id,
        KrptPassportRenewHandler.Id,
    };

    public async Task PublishAsync(KrptPassportAudit audit, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(audit);
        ct.ThrowIfCancellationRequested();
        var refused = audit.EventType.EndsWith(".refused", StringComparison.Ordinal);
        var legalAuthority = LegalAuthorityTriggers.Contains(audit.TriggerId);
        try
        {
            // WaitAsync bounds a transport that ignores the token; awaiting it alone would hang.
            await publisher.PublishAsync(
                refused ? "korenet-compliance-errors" : "sentinel-events", new
                {
                    eventType = audit.EventType,
                    correlationId = audit.CorrelationId,
                    causationId = audit.CausationId,
                    timestampUtc = audit.TimestampUtc,
                    source = "krpt-passport",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? legalAuthority ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    documentIssuedByHandler = false,
                    documentRevokedByHandler = false,
                    approvalGrantedByHandler = false,
                    legalAuthorityHeldByHandler = false,
                }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
