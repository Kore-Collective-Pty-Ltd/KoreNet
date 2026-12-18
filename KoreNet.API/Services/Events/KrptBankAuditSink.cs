using KoreNet.Common.Krpt;

namespace KoreNet.API.Messaging;

/// <summary>
/// The audit carries a `subjectReference` pseudonym plus `referenceShape`, and never an account
/// number, an IBAN, a balance or a confirmation field, so a bus consumer cannot mistake a
/// reported participant event for a bank confirmation. The governing rule is "NO FAKE BANK
/// CONFIRMATIONS": publishing a confirmation-shaped payload here would recreate exactly the
/// failure where placeholder bank data was consumed downstream as fact.
/// </summary>
public sealed class KrptBankAuditSink(IEventPublisher publisher) : IKrptBankAuditSink
{
    public async Task PublishAsync(KrptBankAudit audit, CancellationToken ct)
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
                source = "krpt-bank",
                triggerId = audit.TriggerId,
                organizationId = audit.OrganizationId,
                subjectReference = audit.SubjectReference,
                referenceShape = audit.ReferenceShape,
                reportedBy = audit.SourceSystem,
                severity = refused ? "HIGH" : "INFO",
                status = audit.Status,
                auditClassification = "REGULATED",
                dataClassification = "RESTRICTED",
                bankConfirmationVerified = false,
                balanceVerifiedByHandler = false,
                accountVerifiedByHandler = false,
                fundsMovedByHandler = false,
                financialStateChanged = false,
                externalAuthorityVerified = false,
                participantStateChangedByHandler = false,
                onboardingEvidenceVerifiedByHandler = false,
            }, ct).WaitAsync(ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        ct.ThrowIfCancellationRequested();
    }
}
