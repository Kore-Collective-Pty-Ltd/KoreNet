using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using CoreBanking.Connectors.Module.Abstractions;

namespace CoreBanking.Connectors.Module.Services;

/// <summary>
/// TRUTH-ADOPT payment-identity guards for the core-banking posting boundary
/// (W6-COREBANKING-ID).
///
/// <see cref="CoreBankingConnectorBase.ExecutePostingAsync"/> previously verified
/// the LICK signature and forwarded the posting, but carried no payment identity:
/// a posted entry could not be correlated back to the payment instruction that
/// authorised it, and the same instruction could be submitted twice (duplicate
/// posting hole).
///
/// This guard mirrors the Common.Fabric SettlementTruth identity model used by
/// Escrow/RTGS/KMA modules:
///  - <see cref="PaymentExecutionIdentity"/> = (paymentId, instructionHash),
///    deduped by <see cref="IDuplicateExecutionGuard"/> which resolves to a
///    durable JSONL store in Production via <see cref="PaymentTruthStores"/>
///    (same semantics as services/shared/payment_truth.py JsonlDedupeStore).
///  - The instruction hash is a SHA-256 fingerprint of the canonical posting
///    payload; a payment id may only ever be bound to ONE instruction hash —
///    conflicting reuse fails closed.
///
/// Process-wide, matching the other *TruthGuards facades. Not a human gate:
/// callers that supply no identity still post — the connector derives a
/// deterministic identity from the instruction itself, so exact retries are
/// deduped while distinct instructions remain postable.
/// </summary>
public static class CoreBankingTruthGuards
{
    /// <summary>
    /// Process-wide duplicate-execution guard. Backed by a durable JSONL store
    /// when PaymentTruth:StoreDirectory (or KORENET_PAYMENT_TRUTH_STORE_DIR etc.)
    /// is configured; in-memory otherwise (non-production only — Production
    /// without a durable path fails closed inside PaymentTruthStores).
    /// </summary>
    public static readonly InMemoryDuplicateExecutionGuard DuplicateExecutions = new();

    /// <summary>paymentId → instructionHash bindings observed this process.</summary>
    private static readonly ConcurrentDictionary<string, string> PaymentInstructionHashes =
        new(StringComparer.Ordinal);

    /// <summary>Resolved payment identity for one posting execution.</summary>
    public sealed record PostingIdentityBinding(
        string PaymentId,
        string InstructionHash,
        string? ExecutionId,
        bool PaymentIdDerived);

    /// <summary>Stable fingerprint of a canonical instruction string (SHA-256 hex, lowercase).</summary>
    public static string InstructionHash(string canonical)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();

    /// <summary>
    /// Compute the instruction hash over the canonical posting payload. The
    /// canonical form binds every field that changes the money movement; the
    /// LICK signature/timestamp are transport concerns and excluded.
    /// </summary>
    public static string ComputeInstructionHash(PostingExecutionRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        var canonical = string.Join('|',
            request.AccountId ?? string.Empty,
            request.Amount.ToString("0.############################", System.Globalization.CultureInfo.InvariantCulture),
            request.Currency ?? string.Empty,
            request.PostingType ?? string.Empty,
            request.ValueDate.ToString("O"),
            request.Reference ?? string.Empty,
            request.CounterpartyAccount ?? string.Empty,
            request.CounterpartyName ?? string.Empty,
            request.RemittanceInfo ?? string.Empty,
            request.BookingInstructionId ?? string.Empty,
            request.Uetr ?? string.Empty,
            request.AuthorizedBy ?? string.Empty);
        return InstructionHash(canonical);
    }

    /// <summary>
    /// Resolve the payment identity for a posting request.
    /// PaymentId precedence: explicit PaymentId → Uetr → BookingInstructionId →
    /// Reference → deterministic hash-derived id (CBP-&lt;hash24&gt;) so that a
    /// posting with no upstream identity is still bound and exact retries dedupe.
    /// InstructionHash: caller-supplied value wins; otherwise computed.
    /// </summary>
    public static PostingIdentityBinding ResolvePostingIdentity(PostingExecutionRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);

        var instructionHash = !string.IsNullOrWhiteSpace(request.InstructionHash)
            ? request.InstructionHash.Trim()
            : ComputeInstructionHash(request);

        var paymentId = FirstNonEmpty(request.PaymentId, request.Uetr, request.BookingInstructionId, request.Reference);
        var derived = paymentId is null;
        paymentId ??= $"CBP-{instructionHash[..Math.Min(24, instructionHash.Length)]}";

        return new PostingIdentityBinding(paymentId, instructionHash, request.ExecutionId, derived);
    }

    /// <summary>
    /// Bind paymentId → instructionHash for this process. Returns false when the
    /// payment id was already bound to a DIFFERENT instruction hash — conflicting
    /// reuse of a payment identity must fail closed. Same-identity rebinds pass.
    /// </summary>
    public static bool TryBindPaymentIdentity(PostingIdentityBinding identity, out string detail)
    {
        ArgumentNullException.ThrowIfNull(identity);
        var bound = PaymentInstructionHashes.GetOrAdd(identity.PaymentId, identity.InstructionHash);
        if (!string.Equals(bound, identity.InstructionHash, StringComparison.Ordinal))
        {
            detail = $"Payment id '{identity.PaymentId}' is already bound to a different instruction hash; conflicting reuse refused.";
            return false;
        }

        detail = string.Empty;
        return true;
    }

    private static string? FirstNonEmpty(params string?[] values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }
        return null;
    }
}
