using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using KoreReconcile.Data.Entities;

namespace KoreReconcile.Services;

/// <summary>
/// W6 settlement-truth wiring for the reconciliation pipeline's evidence
/// production points (PollingWorker bank-observation results).
///
/// The reconciliation workers observe bank-side facts (message ACKs, nostro
/// debits, GPI statuses, beneficiary inbound visibility / credit postings).
/// Those observations are recorded into the canonical settlement-evidence
/// store so read/report surfaces (UETR search, dashboards, GBCC, OmniView)
/// can project them by true <see cref="SettlementEvidenceClass"/> instead of
/// re-deriving "settled" from internal state.
///
/// Class discipline (never promote):
///  - Bank message ACK observed            → TransportAck
///  - Beneficiary-leg credit posting seen  → DestinationPosting
///  - Nostro debit / GPI intermediate      → not recorded (internal rail
///    mechanics, not destination evidence)
///  - BeneficiaryCredit / EndToEndCompletion are NEVER minted here — no
///    authenticated beneficiary-credit evidence channel exists on this path.
///
/// The register resolves through <see cref="PaymentTruthStores"/>: durable
/// JSONL backing + shared cross-module fact journal when a store directory
/// is configured (KORENET_PAYMENT_TRUTH_STORE_DIR / PaymentTruth:StoreDirectory);
/// in-memory only for non-production hosts — Production without a durable
/// path fails closed at resolution.
/// </summary>
public static class KoreReconcileTruthGuards
{
    /// <summary>Process-wide settlement-evidence register (durable when configured).</summary>
    public static readonly ISettlementEvidenceRegister EvidenceRegister = new InMemorySettlementEvidenceRegister();

    /// <summary>Canonical payment identity: UETR, else KoreId, else the recon transaction id.</summary>
    public static string PaymentIdentityFor(ReconcileTransactionEntity transaction)
        => !string.IsNullOrWhiteSpace(transaction.Uetr) ? transaction.Uetr.Trim()
            : !string.IsNullOrWhiteSpace(transaction.KoreId) ? transaction.KoreId.Trim()
            : $"KORECON-{transaction.Id}";

    /// <summary>Stable fingerprint of the observed provider payload.</summary>
    public static string PayloadHash(string? payload)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload ?? string.Empty))).ToLowerInvariant();

    /// <summary>
    /// Record a bank message acknowledgement as a TransportAck fact —
    /// delivery mechanics only, never settlement.
    /// </summary>
    public static Task RecordTransportAckAsync(
        ReconcileTransactionEntity transaction, string issuer, string? rawPayload,
        string correlationId, CancellationToken cancellationToken)
        => RecordAsync(SettlementEvidenceClass.TransportAck, transaction, issuer, rawPayload, correlationId, cancellationToken);

    /// <summary>
    /// Record a beneficiary-leg credit posting observed by the inbound
    /// visibility provider as a DestinationPosting fact — a posting observed
    /// on the destination institution's ledger. This is the strongest class
    /// this path can evidence; it is never BeneficiaryCredit.
    /// </summary>
    public static Task RecordDestinationPostingAsync(
        ReconcileTransactionEntity transaction, string issuer, string? rawPayload,
        string correlationId, CancellationToken cancellationToken)
        => RecordAsync(SettlementEvidenceClass.DestinationPosting, transaction, issuer, rawPayload, correlationId, cancellationToken);

    private static async Task RecordAsync(
        SettlementEvidenceClass evidenceClass,
        ReconcileTransactionEntity transaction,
        string issuer,
        string? rawPayload,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var paymentId = PaymentIdentityFor(transaction);
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-KORECON-{Guid.NewGuid():N}",
            Class: evidenceClass,
            PaymentId: paymentId,
            Amount: transaction.Amount,
            Currency: transaction.Currency,
            Issuer: issuer,
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: PayloadHash(rawPayload),
            CorrelationId: correlationId);

        await EvidenceRegister.RecordAsync(
            fact,
            new PaymentIdentity(paymentId, transaction.Amount, transaction.Currency,
                string.IsNullOrWhiteSpace(transaction.Uetr) ? null : transaction.Uetr.Trim()),
            cancellationToken).ConfigureAwait(false);
    }
}
