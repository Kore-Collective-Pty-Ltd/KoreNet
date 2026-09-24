using System.Text.Json;
using KoreNet.Common.Krpt;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreReconcile.Core.Validation;

public sealed class KrptUetrMissingHandler(
    KrptUetrObservation evidence,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.UETR.MISSING";
    public string TriggerId => Id;

    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        ValidateAsync(envelope, true, ct);

    internal async Task<KrptDispatchResult> ValidateAsync(KrptEnvelope envelope, bool expectMissing, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        var triggerId = expectMissing ? Id : KrptUetrInvalidHandler.Id;
        ct.ThrowIfCancellationRequested();
        try
        {
            if (envelope.TriggerId != triggerId || envelope.Domain != "UETR" ||
                envelope.Kind != KrptKind.Alert || envelope.Risk != KrptRisk.High ||
                envelope.Authorization != KrptAuthorization.Service || envelope.Boundary != KrptBoundary.InternalTruth ||
                envelope.Version != "1.0.0" || envelope.AuditClassification != "FINANCIAL" ||
                envelope.DataClassification != "RESTRICTED" || !Token(envelope.CorrelationId) ||
                !Token(envelope.KrptId) || !Token(envelope.CausationId) || !Token(envelope.IdempotencyKey))
                return await RefuseAsync(envelope, triggerId, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

            if (envelope.ExecutionMode != KrptExecutionMode.Validate)
                return await RefuseAsync(envelope, triggerId, "UNSUPPORTED_MODE",
                    envelope.ExecutionMode == KrptExecutionMode.Observe ? KrptRefusalReason.ObserveMode : KrptRefusalReason.NotAuthorized, ct);

            if (evidence is null || !Token(evidence.OrganizationId) || !Token(evidence.EntityId) ||
                !Token(evidence.SourceSystem) || !Token(evidence.EvidenceReference) || evidence.Value is { Length: > 128 } ||
                evidence.OrganizationId != envelope.OrganizationId || evidence.EntityId != envelope.EntityId ||
                evidence.SourceSystem != envelope.SourceSystem || envelope.SourceEventId != envelope.CausationId ||
                envelope.EvidenceReferences is not { Count: 1 } || envelope.EvidenceReferences[0] != evidence.EvidenceReference ||
                evidence.ObservedAtUtc == default || evidence.ObservedAtUtc.Offset != TimeSpan.Zero ||
                envelope.CreatedAt == default || envelope.CreatedAt.Offset != TimeSpan.Zero ||
                evidence.ObservedAtUtc > envelope.CreatedAt || envelope.CreatedAt > DateTimeOffset.UtcNow)
                return await RefuseAsync(envelope, triggerId, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

            await EmitAsync(envelope, "krpt.uetr.started", "VALIDATING_SUPPLIED_EVIDENCE", ct);
            var validation = new UetrValidator(NullLogger<UetrValidator>.Instance).Validate(evidence.Value);
            var missing = validation.ErrorCode == UetrErrorCode.Empty;
            var supported = expectMissing ? missing : !missing && !validation.IsValid;
            var status = supported ? (expectMissing ? "UETR_MISSING" : "UETR_INVALID") : "ASSERTION_NOT_SUPPORTED";
            await EmitAsync(envelope, supported ? "krpt.uetr.failed" : "krpt.uetr.refused", status, ct);
            ct.ThrowIfCancellationRequested();
            var detail = JsonSerializer.Serialize(new
            {
                scope = "supplied-uetr-field-validation", assertionSupported = supported,
                errorCode = validation.ErrorCode.ToString(), provenance = "caller-supplied-unverified",
                settlementVerified = false, financialStateChanged = false,
                normalization = "Trim surrounding whitespace; original value unchanged.",
            });
            return supported ? KrptDispatchResult.Ran(triggerId, envelope.CorrelationId) with { Detail = detail }
                : KrptDispatchResult.Refuse(triggerId, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch, detail);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            try { await EmitAsync(envelope, "krpt.uetr.failed", "CANCELLED", timeout.Token); }
            catch (Exception) { throw new OperationCanceledException("UETR validation cancelled; terminal audit delivery failed.", ct); }
            throw new OperationCanceledException("UETR validation cancelled.", ct);
        }
    }

    private async Task<KrptDispatchResult> RefuseAsync(KrptEnvelope envelope, string triggerId,
        string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "krpt.uetr.refused", status, ct);
        return KrptDispatchResult.Refuse(triggerId, Safe(envelope.CorrelationId), reason, status);
    }

    private Task EmitAsync(KrptEnvelope envelope, string eventType, string status, CancellationToken ct) =>
        KrptUetrMatchedHandler.EmitAuditAsync(envelope with
        {
            TriggerId = envelope.TriggerId == KrptUetrInvalidHandler.Id ? KrptUetrInvalidHandler.Id : Id,
            CorrelationId = Safe(envelope.CorrelationId), CausationId = Safe(envelope.CausationId),
        }, eventType, status, auditSink, logger, ct);

    private static string Safe(string? value) => Token(value) ? value! : "invalid";
    private static bool Token(string? value) => value is { Length: > 0 and <= 128 } &&
        value.All(character => char.IsAsciiLetterOrDigit(character) || character is '-' or '_' or '.' or ':');
}

public sealed class KrptUetrInvalidHandler(
    KrptUetrObservation evidence,
    IKrptUetrAuditSink auditSink,
    ILogger<KrptUetrMatchedHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.UETR.INVALID";
    private readonly KrptUetrMissingHandler _validation = new(evidence, auditSink, logger);
    public string TriggerId => Id;
    public Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default) =>
        _validation.ValidateAsync(envelope, false, ct);
}