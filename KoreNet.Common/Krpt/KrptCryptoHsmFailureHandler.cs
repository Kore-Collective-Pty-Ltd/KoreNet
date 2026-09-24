using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.Common.Krpt;

/// <summary>
/// The terminal outcome of an in-process HSM operation, as observed by the caller that
/// performed it. Constructed by the producer, never bound from a request body.
/// </summary>
public sealed record KrptHsmOperationOutcome(
    string Operation,
    string KeyReference,
    bool Completed,
    KrptHsmFailureClass FailureClass,
    string FailureCode,
    DateTimeOffset ObservedAtUtc);

/// <summary>
/// Why an HSM operation did not complete. The distinction is the point of the type: only
/// <see cref="ModuleFailure"/> is evidence that the hardware security module failed.
///
/// Reaching the module is a precondition of using it, so "could not reach it" and "it failed"
/// are different claims. A producer that conflated them would raise a CRITICAL hardware alert
/// the first time a vault URI was wrong or an identity held no access policy - asserting a
/// module failure that never happened, in a SECURITY-classified domain. That is the hazard
/// KRPT.CRYPTO.SIGNATURE_FAILURE's contract prevents by refusing any terminal audit it did not
/// observe itself.
/// </summary>
public enum KrptHsmFailureClass
{
    /// <summary>No failure; the operation completed.</summary>
    None,

    /// <summary>Unresolvable vault, wrong URI, absent key. Not an HSM failure.</summary>
    Configuration,

    /// <summary>Denied: no access policy or role for the calling identity. Not an HSM failure.</summary>
    Authorization,

    /// <summary>DNS, TLS or timeout before the module was engaged. Not an HSM failure.</summary>
    Connectivity,

    /// <summary>The module itself rejected or failed the operation. This is an HSM failure.</summary>
    ModuleFailure,
}

/// <summary>
/// Records that an in-process HSM operation failed at the module.
///
/// Reachable only under a caller-selected VALIDATE: this trigger is an ALERT declared OBSERVE,
/// and KrptDispatcher refuses any envelope carrying Observe before a handler is reached.
///
/// The outcome is supplied by the producer that performed the operation. An externally asserted
/// HSM failure is precisely what this trigger must never be able to record, and the domain's
/// other hazard applies too: the audit emits a pseudonymous key reference, never key material,
/// and claims no cryptographic operation occurred.
/// </summary>
public sealed class KrptCryptoHsmFailureHandler(
    KrptHsmOperationOutcome outcome,
    IKrptKeyLifecycleAuditSink auditSink,
    ILogger<KrptCryptoHsmFailureHandler> logger) : IKrptTriggerHandler
{
    public const string Id = "KRPT.CRYPTO.HSM_FAILURE";

    public string TriggerId => Id;

    public async Task<KrptDispatchResult> HandleAsync(KrptEnvelope envelope, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(envelope);
        ct.ThrowIfCancellationRequested();

        if (envelope.TriggerId != Id || envelope.Domain != "CRYPTO" ||
            envelope.Kind != KrptKind.Alert || envelope.Risk != KrptRisk.Critical ||
            envelope.Authorization != KrptAuthorization.Service ||
            envelope.Boundary != KrptBoundary.InternalTruth ||
            envelope.AuditClassification != "SECURITY" || envelope.DataClassification != "RESTRICTED" ||
            string.IsNullOrWhiteSpace(envelope.CorrelationId) || string.IsNullOrWhiteSpace(envelope.KrptId))
            return await RefuseAsync(envelope, "INVALID_ENVELOPE", KrptRefusalReason.EvidenceMismatch, ct);

        if (envelope.ExecutionMode != KrptExecutionMode.Validate)
            return await RefuseAsync(envelope, "UNSUPPORTED_MODE",
                envelope.ExecutionMode == KrptExecutionMode.Observe
                    ? KrptRefusalReason.ObserveMode
                    : KrptRefusalReason.NotAuthorized, ct);

        if (outcome is null || string.IsNullOrWhiteSpace(outcome.Operation) ||
            string.IsNullOrWhiteSpace(outcome.KeyReference) || outcome.ObservedAtUtc == default ||
            outcome.ObservedAtUtc.Offset != TimeSpan.Zero || envelope.CreatedAt == default ||
            outcome.ObservedAtUtc > envelope.CreatedAt)
            return await RefuseAsync(envelope, "INVALID_EVIDENCE", KrptRefusalReason.EvidenceMismatch, ct);

        if (outcome.Completed || outcome.FailureClass != KrptHsmFailureClass.ModuleFailure)
        {
            var status = outcome.Completed
                ? "OPERATION_COMPLETED"
                : $"NOT_A_MODULE_FAILURE_{outcome.FailureClass}".ToUpperInvariant();
            await EmitAsync(envelope, "krpt.crypto.hsm_failure.refused", status, ct);
            return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, KrptRefusalReason.EvidenceMismatch,
                JsonSerializer.Serialize(new
                {
                    scope = "in-process-hsm-operation-outcome",
                    assertionSupported = false,
                    failureClass = outcome.FailureClass.ToString(),
                    rationale = "Only a failure at the module is an HSM failure; unreachable, "
                        + "misconfigured and unauthorized are not.",
                }));
        }

        await EmitAsync(envelope, "krpt.crypto.hsm_failure.recorded", outcome.FailureCode, ct);
        ct.ThrowIfCancellationRequested();
        return KrptDispatchResult.Ran(Id, envelope.CorrelationId) with
        {
            Detail = JsonSerializer.Serialize(new
            {
                scope = "in-process-hsm-operation-outcome",
                assertionSupported = true,
                operation = outcome.Operation,
                failureClass = outcome.FailureClass.ToString(),
                failureCode = outcome.FailureCode,
                provenance = "observed-in-process",
                keyMaterialDisclosed = false,
                cryptographicOperationClaimed = false,
            }),
        };
    }

    private async Task<KrptDispatchResult> RefuseAsync(
        KrptEnvelope envelope, string status, KrptRefusalReason reason, CancellationToken ct)
    {
        await EmitAsync(envelope, "krpt.crypto.hsm_failure.refused", status, ct);
        return KrptDispatchResult.Refuse(Id, envelope.CorrelationId, reason, status);
    }

    private Task EmitAsync(KrptEnvelope envelope, string eventType, string status, CancellationToken ct)
    {
        var audit = new KrptKeyLifecycleAudit(
            eventType, envelope.CorrelationId, envelope.CausationId, Id,
            envelope.OrganizationId ?? string.Empty,
            KrptPii.Reference(outcome?.KeyReference), "pseudonymous-key-reference",
            DateTimeOffset.UtcNow, status);
        logger.LogInformation("{KrptHsmFailureAudit}", JsonSerializer.Serialize(audit));
        return auditSink.PublishAsync(audit, ct);
    }
}
