using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreReconcile.Core.Validation;

public sealed record KrptUetrObservation(
    string? Value, string EvidenceReference, string SourceSystem,
    string OrganizationId, string EntityId, DateTimeOffset ObservedAtUtc);

public sealed record KrptUetrComparisonEvidence(
    KrptUetrObservation Canonical, KrptUetrObservation Observed);

public sealed record KrptUetrAudit(
    string EventType, string CorrelationId, string? CausationId,
    DateTimeOffset TimestampUtc, string TriggerId, string Status);

public interface IKrptUetrAuditSink
{
    Task PublishAsync(KrptUetrAudit audit, CancellationToken ct);
}

public sealed class KrptUetrMatchedHandler(
    KrptUetrComparisonEvidence evidence,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.UETR.MATCHED";
    private readonly UetrValidator _validator = new(NullLogger<UetrValidator>.Instance);
    public string TriggerId => Id;

    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        CompareAsync(envelope, Id, true, ct);

    internal async Task<KrptDispatchResult> CompareAsync(KrptEnvelope envelope, string triggerId, bool expectMatch, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        try
        {
            return await CompareCoreAsync(envelope, triggerId, expectMatch, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var auditTimeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try
            {
                await EmitAsync(envelope, "krpt.uetr.failed", "CANCELLED", auditTimeout.Token)
                    .WaitAsync(auditTimeout.Token);
            }
            catch (Exception)
            {
                throw new OperationCanceledException("UETR comparison cancelled; terminal audit delivery failed.", ct);
            }
            throw new OperationCanceledException("UETR comparison cancelled.", ct);
        }
    }

    private async Task<KrptDispatchResult> CompareCoreAsync(KrptEnvelope envelope, string triggerId, bool expectMatch, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();
        if (envelope.TriggerId != triggerId || envelope.Domain != "UETR" ||
            string.IsNullOrWhiteSpace(envelope.CorrelationId) || string.IsNullOrWhiteSpace(envelope.KrptId))
            throw new ArgumentException("Invalid UETR comparison envelope.", nameof(envelope));

        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
        {
            await EmitAsync(envelope, "krpt.uetr.refused", "UNSUPPORTED_MODE", ct);
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId,
                envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized,
                "UETR comparison supports Validate mode only.");
        }

        if (envelope.Kind != (expectMatch ? KrptKind.Event : KrptKind.Alert) ||
            envelope.Risk != KrptRisk.High || envelope.Authorization != KrptAuthorization.Service ||
            envelope.Boundary != KrptBoundary.InternalTruth || envelope.Version != "1.0.0" ||
            envelope.AuditClassification != "FINANCIAL" || envelope.DataClassification != "RESTRICTED" ||
            string.IsNullOrWhiteSpace(envelope.IdempotencyKey))
        {
            await EmitAsync(envelope, "krpt.uetr.refused", "CATALOG_CONTRACT_CHANGED", ct);
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.NotAuthorized,
                "Canonical UETR comparison contract changed.");
        }

        await EmitAsync(envelope, "krpt.uetr.started", "VALIDATING_SUPPLIED_EVIDENCE", ct);
        ct.ThrowIfCancellationRequested();
        if (!ValidEvidence(envelope))
        {
            await EmitAsync(envelope, "krpt.uetr.failed", "INVALID_EVIDENCE", ct);
            return KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                "Two valid, distinct source observations bound to the same organization and entity are required.");
        }

        var comparison = _validator.Compare(evidence.Canonical.Value!, evidence.Observed.Value!);
        var matched = comparison.CanonicalIsValid && comparison.ObservedIsValid && comparison.IsMatch;
        var assertionSupported = comparison.CanonicalIsValid && comparison.ObservedIsValid && comparison.IsMatch == expectMatch;
        await EmitAsync(envelope, matched && assertionSupported ? "krpt.uetr.completed" : "krpt.uetr.failed",
            matched ? (assertionSupported ? "IDENTIFIERS_MATCH" : "ASSERTION_CONTRADICTED") : comparison.MismatchType.ToString(), ct);
        var detail = JsonSerializer.Serialize(new
        {
            scope = "supplied-uetr-identifier-comparison",
            matched,
            assertionSupported,
            normalization = "Trim surrounding whitespace and compare UUID text case-insensitively; original values unchanged.",
            provenance = "caller-supplied-unverified",
            settlementVerified = false,
            mismatchType = comparison.MismatchType.ToString(),
        });
        ct.ThrowIfCancellationRequested();
        return assertionSupported
            ? KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail }
            : KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
    }

    private bool ValidEvidence(KrptEnvelope envelope)
    {
        if (evidence?.Canonical is null || evidence.Observed is null ||
            string.IsNullOrWhiteSpace(envelope.OrganizationId) || string.IsNullOrWhiteSpace(envelope.EntityId) ||
            envelope.CreatedAt == default || envelope.CreatedAt.Offset != TimeSpan.Zero ||
            envelope.EvidenceReferences is null || envelope.EvidenceReferences.Count != 2)
            return false;
        var references = new HashSet<string>(envelope.EvidenceReferences, StringComparer.Ordinal);
        if (references.Count != 2) return false;
        foreach (var observation in new[] { evidence.Canonical, evidence.Observed })
        {
            if (string.IsNullOrWhiteSpace(observation.SourceSystem) ||
                string.IsNullOrWhiteSpace(observation.EvidenceReference) ||
                observation.OrganizationId != envelope.OrganizationId || observation.EntityId != envelope.EntityId ||
                !references.Contains(observation.EvidenceReference) || observation.ObservedAtUtc == default ||
                observation.ObservedAtUtc.Offset != TimeSpan.Zero || observation.ObservedAtUtc > envelope.CreatedAt ||
                string.IsNullOrWhiteSpace(observation.Value) || observation.Value.Length > 128)
                return false;
        }
        return evidence.Canonical.EvidenceReference != evidence.Observed.EvidenceReference;
    }

    private Task EmitAsync(KrptEnvelope envelope, string eventType, string status, CancellationToken ct) =>
        EmitAuditAsync(envelope, eventType, status, auditSink, logger, ct);

    internal static async Task EmitAuditAsync(KrptEnvelope envelope, string eventType, string status,
        IKrptUetrAuditSink auditSink, ILogger<KrptUetrMatchedHandler> logger, CancellationToken ct)
    {
        var audit = new KrptUetrAudit(eventType, envelope.CorrelationId, envelope.CausationId,
            DateTimeOffset.UtcNow, envelope.TriggerId, status);
        ct.ThrowIfCancellationRequested();
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
        timeout.CancelAfter(KrptAuditDelivery.Bound);
        var loggingFailed = false;
        try
        {
            logger.LogInformation("{KrptUetrAudit}", JsonSerializer.Serialize(audit));
        }
        catch (Exception)
        {
            loggingFailed = true;
        }
        var publicationFailed = false;
        try
        {
            await auditSink.PublishAsync(audit, timeout.Token).WaitAsync(timeout.Token);
            timeout.Token.ThrowIfCancellationRequested();
        }
        // A bound expiry is a timeout, not the sink refusing; the caller's token is not cancelled.
        catch (OperationCanceledException) when (KrptAuditDelivery.IsBoundExpiry(timeout.Token, ct))
        {
            throw KrptAuditDelivery.Timeout("UETR comparison audit delivery");
        }
        catch (Exception) when (!ct.IsCancellationRequested)
        {
            publicationFailed = true;
        }
        catch (Exception)
        {
            throw new OperationCanceledException("UETR comparison cancelled.", ct);
        }
        ct.ThrowIfCancellationRequested();
        if (loggingFailed)
        {
            try
            {
                timeout.Token.ThrowIfCancellationRequested();
                await auditSink.PublishAsync(audit with { EventType = "krpt.uetr.failed", Status = "LOGGING_FAILED" }, timeout.Token)
                    .WaitAsync(timeout.Token);
                timeout.Token.ThrowIfCancellationRequested();
            }
            catch (Exception) when (!ct.IsCancellationRequested)
            {
                publicationFailed = true;
            }
            catch (Exception)
            {
                throw new OperationCanceledException("UETR comparison cancelled.", ct);
            }
        }
        ct.ThrowIfCancellationRequested();
        if (publicationFailed)
            throw new InvalidOperationException("UETR comparison audit delivery failed.");
        if (loggingFailed)
            throw new InvalidOperationException("UETR comparison audit logging failed.");
    }
}

public sealed class KrptUetrUnmatchedHandler(
    KrptUetrComparisonEvidence evidence,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.UETR.UNMATCHED";
    private readonly KrptUetrMatchedHandler _comparison = new(evidence, auditSink, logger);
    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        _comparison.CompareAsync(envelope, Id, false, ct);
}