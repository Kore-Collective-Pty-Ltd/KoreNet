using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreSwiftNet.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the SWIFT gateway payment
/// boundary (<see cref="SwiftNetGatewayService.ProcessPaymentAsync"/>,
/// <see cref="SwiftNetGatewayService.ProcessPain001Async"/> and
/// <see cref="SwiftNetGatewayService.ProcessPacs008Async"/>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the canonical UETR (or an XML-content fingerprint when no UETR is
///    present) + instruction hash binding amount, currency, IBANs or the
///    message payload — the same payment/message can never be submitted
///    twice across retries, concurrent callers, delayed callbacks or
///    failover. Ambiguous outcomes are marked indeterminate and block
///    resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: message-bus
///    publication and live SWIFT outbound acceptance are recorded as
///    TransportAck only. Beneficiary credit, rail settlement and
///    end-to-end completion are NEVER minted here — this gateway observes
///    transport acceptance, not settlement facts.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the beneficiary IBAN
///    arrives inside the payment request/message itself and actual
///    destination confirmation arrives asynchronously — there is no
///    authenticated instruction-of-record baseline to compare against, so
///    destination fields are bound into the dedupe instruction hash.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/> /
///    <see cref="InMemoryAtomicityGuard"/>: every response on these paths
///    is a non-terminal transport acknowledgement (Success/ErrorMessage);
///    no completion claim is made and each op is a single message
///    submission, not a multi-leg atomic operation.
/// </summary>
internal static class SwiftNetTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>Fingerprint of an ISO 20022 message payload.</summary>
    public static string PayloadHash(string xml)
        => InstructionHash($"swiftnet-payload|{xml}");

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// SWIFT transport path. Only TransportAck is recorded;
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
            FactId: $"FACT-SWIFTNET-{Guid.NewGuid():N}",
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
