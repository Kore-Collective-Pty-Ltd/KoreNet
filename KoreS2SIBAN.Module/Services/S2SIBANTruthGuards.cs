using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreS2SIBAN.Module.Models;

namespace KoreS2SIBAN.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the S2S IBAN transfer boundary
/// (<see cref="S2SIBANOrchestrationService.ProcessIBANTransferAsync"/> —
/// validation → compliance → MT103 build → SWIFT dispatch).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the UETR when supplied (otherwise a sender/beneficiary/amount
///    composite) + instruction hash binding sender IBAN, beneficiary
///    IBAN/name/BIC, amount, currency, reference and correspondent — the
///    same transfer can never be dispatched twice across retries,
///    concurrent callers, delayed callbacks or failover. Ambiguous
///    outcomes are marked indeterminate and block resubmission until
///    resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: SWIFT network
///    dispatch acceptance is recorded as TransportAck only.
///    Beneficiary credit, rail settlement and end-to-end completion are
///    NEVER minted here — dispatch acceptance is transport truth, not
///    settlement truth.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the beneficiary
///    IBAN/name/BIC arrive inside the transfer request itself — there is
///    no separate authenticated instruction-of-record baseline to compare
///    the actual destination against before MT103 build, so destination
///    fields are bound into the dedupe instruction hash instead of a
///    vacuous self-evaluation. IBAN/BIC correctness is enforced by
///    <c>IIBANValidationService</c> upstream of message build.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/> /
///    <see cref="InMemoryAtomicityGuard"/>: the response status is the
///    SWIFT network status (a non-terminal acknowledgement), not a
///    completion claim; each transfer is a single MT103 dispatch, not a
///    multi-leg atomic operation.
/// </summary>
internal static class S2SIBANTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();

    /// <summary>Stable fingerprint of the authenticated transfer instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Payment identity for dedupe: the UETR when supplied, otherwise a
    /// composite of the economically significant fields.
    /// </summary>
    public static string PaymentIdentityFor(IBANTransferRequest request)
        => string.IsNullOrWhiteSpace(request.Uetr)
            ? $"S2SIBAN|{request.SenderIban}|{request.BeneficiaryIban}|{request.Amount}|{request.Currency}|{request.ReferenceText}"
            : request.Uetr.Trim();

    /// <summary>Instruction hash binding every economically significant field.</summary>
    public static string InstructionHashFor(IBANTransferRequest request)
        => InstructionHash(
            $"s2siban-transfer|{request.SenderIban}|{request.BeneficiaryIban}|{request.BeneficiaryName}|" +
            $"{request.BeneficiaryBankBic}|{request.Amount}|{request.Currency}|{request.ReferenceText}|" +
            $"{request.SecondaryCorrespondent ?? string.Empty}");

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// SWIFT dispatch path. Only TransportAck is recorded;
    /// BeneficiaryCredit / EndToEndCompletion are never minted.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        string? uetr,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-S2SIBAN-{Guid.NewGuid():N}",
            Class: evidenceClass,
            PaymentId: paymentId,
            Amount: amount,
            Currency: currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: payloadHash,
            CorrelationId: correlationId);
        return EvidenceRegister.RecordAsync(
            fact, new PaymentIdentity(paymentId, amount, currency, uetr), ct);
    }
}
