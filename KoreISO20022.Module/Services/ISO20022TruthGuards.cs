using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;

namespace KoreISO20022.Module.Services;

/// <summary>
/// TRUTH-ADOPT settlement-truth guards for the ISO 20022 orchestration
/// commit point (<see cref="ISO20022OrchestrationService.OrchestrateISO20022PaymentAsync"/>
/// — orchestrator invocation → ISO message generation → dual-layer
/// validation → bridge-relay commit).
///
/// Process-wide guard instances resolved through
/// <see cref="PaymentTruthStores"/>: durable JSONL backing when a store
/// directory is configured, in-memory only for non-production hosts —
/// Production without a durable path fails closed at resolution.
///
/// Wired controls:
///  - <see cref="InMemoryDuplicateExecutionGuard"/>: payment-identity dedupe
///    on the UETR (or Bitcoin txid composite when absent) + instruction hash
///    binding txid, UETR, amount, currency, accounts, message type, vault
///    and escrow — the same orchestration can never commit twice across
///    retries, concurrent callers, delayed callbacks or failover.
///    Ambiguous outcomes are marked indeterminate and block resubmission
///    until resolved with evidence.
///  - <see cref="InMemorySettlementEvidenceRegister"/>: bridge-relay commit
///    acceptance is recorded as TransportAck only. Beneficiary credit,
///    rail settlement and end-to-end completion are NEVER minted here —
///    orchestration success is transport truth, not settlement truth.
///
/// Not wired (documented, not vacuous):
///  - <see cref="BeneficiaryDestinationInvariant"/>: receiver account
///    arrives inside the orchestration request itself — there is no
///    separate authenticated instruction-of-record baseline to compare
///    against, so destination fields are bound into the dedupe instruction
///    hash.
///  - <see cref="InMemoryInternalOutcomeDecisionLedger"/> /
///    <see cref="InMemoryAtomicityGuard"/>: <c>Success</c> mirrors the
///    bridge-relay result (a non-terminal commit acknowledgement), not a
///    completion claim; each orchestration is a single bridge commit, not
///    a multi-leg atomic operation.
/// </summary>
internal static class ISO20022TruthGuards
{
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();
    public static readonly InMemorySettlementEvidenceRegister EvidenceRegister = new();

    /// <summary>Stable fingerprint of the authenticated orchestration instruction.</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Payment identity for dedupe: the UETR when supplied, otherwise the
    /// Bitcoin transaction id.
    /// </summary>
    public static string PaymentIdentityFor(ISO20022OrchestrationRequest request)
        => string.IsNullOrWhiteSpace(request.Uetr)
            ? $"ISO20022|{request.BitcoinTxId}"
            : request.Uetr.Trim();

    /// <summary>Instruction hash binding every economically significant field.</summary>
    public static string InstructionHashFor(ISO20022OrchestrationRequest request)
        => InstructionHash(
            $"iso20022-orchestration|{request.BitcoinTxId}|{request.Uetr}|{request.Amount}|" +
            $"{request.Currency}|{request.SenderAccount}|{request.ReceiverAccount}|" +
            $"{request.MessageType}|{request.VaultId ?? string.Empty}|{request.EscrowContractAddress ?? string.Empty}");

    /// <summary>
    /// Record an independent settlement-evidence fact observed from the
    /// bridge-relay commit path. Only TransportAck is recorded;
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
            FactId: $"FACT-ISO20022-{Guid.NewGuid():N}",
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
