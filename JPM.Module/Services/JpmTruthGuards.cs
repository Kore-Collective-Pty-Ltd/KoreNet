using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using JPM.Module.Models;

namespace JPM.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the JPMorgan Chase payment
/// orchestration boundary (<see cref="JpmOrchestrationService.ProcessPaymentAsync"/>
/// and the standalone
/// <see cref="JpmOrchestrationService.CreatePaymentInstructionAsync"/> entry
/// reached directly from <c>JpmController payment/instruction</c>).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the client reference (or debit/credit/amount/currency composite
///    when no reference is supplied) + instruction hash binding debit
///    account, credit account, credit bank BIC, amount, currency, payment
///    type, purpose and remittance — the same payment can never be
///    submitted twice across retries, concurrent callers, delayed callbacks
///    or failover, on either the orchestration or the direct instruction
///    endpoint. Ambiguous outcomes are marked indeterminate and block
///    resubmission until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: ledger acceptance
///    is recorded as TransportAck only. Beneficiary credit and end-to-end
///    completion are NEVER minted here — no authenticated
///    beneficiary-credit evidence channel exists on this path.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: the credit account and
///    credit bank BIC arrive inside the payment request itself — there is
///    no separate authenticated instruction-of-record baseline to compare
///    the actual destination against, so the destination fields are bound
///    into the dedupe instruction hash instead of a vacuous self-evaluation.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/> /
///    <see cref="InMemoryAtomicityGuard"/>: the response status is
///    "ACCEPTED" (a non-terminal acknowledgement), not a completion claim;
///    each payment is a single ledger posting, not a multi-leg atomic
///    operation. Terminal settlement truth is owned downstream.
/// </summary>
internal static class JpmTruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();

    /// <summary>Stable fingerprint of the authenticated payment instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Payment identity for dedupe: the client reference when supplied,
    /// otherwise a composite of the economically significant fields.
    /// </summary>
    public static string PaymentIdentityFor(JpmPaymentRequest request)
        => string.IsNullOrWhiteSpace(request.ClientReference)
            ? $"JPM|{request.DebitAccountNumber}|{request.CreditAccountNumber}|{request.Amount}|{request.Currency}|{request.RemittanceInfo}"
            : request.ClientReference.Trim();

    /// <summary>Instruction hash binding every economically significant field.</summary>
    public static string InstructionHashFor(JpmPaymentRequest request)
        => InstructionHash(
            $"jpm-payment|{request.PaymentType}|{request.Priority}|{request.Amount}|{request.Currency}|" +
            $"{request.DebitAccountNumber}|{request.CreditAccountNumber}|{request.CreditBankBIC}|" +
            $"{request.ChargeBearer}|{request.Purpose}|{request.RemittanceInfo}|{request.ValueDate}");

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the JPM
    /// ledger path. Only TransportAck is recorded; BeneficiaryCredit /
    /// EndToEndCompletion are never minted.
    /// </summary>
    public static Task<EvidenceAcceptanceResult> RecordEvidenceAsync(
        SettlementEvidenceClass evidenceClass,
        string paymentId,
        decimal amount,
        string currency,
        string issuer,
        string payloadHash,
        string correlationId,
        CancellationToken ct)
    {
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-JPM-{Guid.NewGuid():N}",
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
            fact, new PaymentIdentity(paymentId, amount, currency), ct);
    }
}
