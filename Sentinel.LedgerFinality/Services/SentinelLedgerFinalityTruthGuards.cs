using System.Security.Cryptography;
using System.Text;
using Common.Fabric.SettlementTruth;
using Sentinel.LedgerFinality.Entities;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// W6 settlement-truth wiring for the ledger-finality pipeline's evidence
/// production points (posting attestations confirmed by the receiving bank).
///
/// A bank posting attestation is bank-issued evidence that a posting was
/// observed — it is recorded as a DESTINATION_POSTING fact. It is NEVER
/// BeneficiaryCredit (attestation statements are not the authenticated
/// beneficiary-credit evidence channel) and never EndToEndCompletion.
///
/// The register resolves through <see cref="PaymentTruthStores"/>: durable
/// JSONL backing + shared cross-module fact journal when a store directory
/// is configured; in-memory only for non-production hosts — Production
/// without a durable path fails closed at resolution.
/// </summary>
public static class SentinelLedgerFinalityTruthGuards
{
    /// <summary>Process-wide settlement-evidence register (durable when configured).</summary>
    public static readonly ISettlementEvidenceRegister EvidenceRegister = new InMemorySettlementEvidenceRegister();

    /// <summary>Canonical payment identity: UETR, else KoreId, else the ledger-finality transaction id.</summary>
    public static string PaymentIdentityFor(LedgerFinalityTransaction transaction)
        => !string.IsNullOrWhiteSpace(transaction.Uetr) ? transaction.Uetr.Trim()
            : !string.IsNullOrWhiteSpace(transaction.KoreId) ? transaction.KoreId.Trim()
            : $"LEDGERFINALITY-{transaction.Id}";

    /// <summary>Stable fingerprint of the attestation payload.</summary>
    public static string PayloadHash(string payload)
        => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(payload ?? string.Empty))).ToLowerInvariant();

    /// <summary>
    /// Record a bank-confirmed posting attestation as a DestinationPosting
    /// fact — a posting observed on the destination institution's ledger,
    /// attested by the receiving bank. Strongest class this path can
    /// evidence; never BeneficiaryCredit / EndToEndCompletion.
    /// </summary>
    public static async Task RecordDestinationPostingAsync(
        LedgerFinalityTransaction transaction,
        PostingAttestation attestation,
        CancellationToken cancellationToken = default)
    {
        var paymentId = PaymentIdentityFor(transaction);
        var payload = $"{attestation.Id}|{attestation.BankCode}|{attestation.Status}|{attestation.Statement}|{attestation.RespondedAt:O}";
        var fact = new SettlementEvidenceFact(
            FactId: $"FACT-LF-{Guid.NewGuid():N}",
            Class: SettlementEvidenceClass.DestinationPosting,
            PaymentId: paymentId,
            Amount: transaction.AmountMinorUnits / 100m,
            Currency: transaction.Currency,
            Issuer: $"BANK-ATTESTATION:{attestation.BankCode}",
            Authenticated: false,
            Authoritative: true,
            Environment: EvidenceEnvironment.PRODUCTION,
            ObservedAt: DateTimeOffset.UtcNow,
            PayloadHash: PayloadHash(payload),
            CorrelationId: attestation.Id.ToString());

        await EvidenceRegister.RecordAsync(
            fact,
            new PaymentIdentity(paymentId, transaction.AmountMinorUnits / 100m, transaction.Currency,
                string.IsNullOrWhiteSpace(transaction.Uetr) ? null : transaction.Uetr.Trim()),
            cancellationToken).ConfigureAwait(false);
    }
}
