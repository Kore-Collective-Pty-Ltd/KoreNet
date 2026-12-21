using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// Routes DIPLOMATIC observations to the bus. Every trigger is auditClassification REGULATED, so
/// refusals go to the compliance topic without exception - an unattributable entry about someone's
/// diplomatic standing is a compliance signal, not a plumbing fault.
///
/// The three LEGAL_AUTHORITY triggers report CRITICAL; STATUS_REQUEST is HIGH, matching the
/// catalog's own risk rather than inflating it. The payload restates
/// accreditationGrantedByHandler=false and accreditationRevokedByHandler=false so no consumer can
/// read krpt.diplomatic.accredit.completed as standing having been granted, or
/// krpt.diplomatic.revoke.completed as it having been withdrawn.
/// </summary>
public sealed class KrptDiplomaticAuditSink(IEventPublisher publisher) : IKrptDiplomaticAuditSink
{
    private static readonly HashSet<string> LegalAuthorityTriggers = new(StringComparer.Ordinal)
    {
        KrptDiplomaticAccreditHandler.Id,
        KrptDiplomaticRevokeHandler.Id,
        KrptDiplomaticCredentialVerifyHandler.Id,
    };

    public async Task PublishAsync(KrptDiplomaticAudit audit, CancellationToken ct)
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
                    source = "krpt-diplomatic",
                    triggerId = audit.TriggerId,
                    organizationId = audit.OrganizationId,
                    subjectReference = audit.SubjectReference,
                    referenceShape = audit.ReferenceShape,
                    severity = refused ? legalAuthority ? "CRITICAL" : "HIGH" : "INFO",
                    status = audit.Status,
                    auditClassification = "REGULATED",
                    accreditationGrantedByHandler = false,
                    accreditationRevokedByHandler = false,
                    credentialVerifiedByHandler = false,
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
