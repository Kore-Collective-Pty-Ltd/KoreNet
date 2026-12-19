using System.Text.Json.Serialization;

namespace Stp.Module.Models;

/// <summary>
/// Bank-side settlement operations — the extension that takes settlement past
/// the connector ledger onto the bank's own GL and account books.
///
/// Every canonical transfer is presettled from the infinity/nostro facility
/// (PRE_SETTLED) before rail dispatch: GL and account postings are made
/// bank-side. Settlement reaches FINAL only on a verified bank-issued
/// acknowledgement matching paymentId + amount + currency + beneficiary, or
/// on independently proven external settlement (DLT finality / provider-settled
/// outcome). Anything else remains presettled and posted — never claimed
/// settled.
/// </summary>

/// <summary>Op-kind keys for the durable settlement-ops store.</summary>
public static class StpOpKinds
{
    /// <summary>Presettlement posting record (facility → settlement-in-transit).</summary>
    public const string Presettlement = "PRESERTTLEMENT";

    /// <summary>Verified bank-issued acknowledgement evidence.</summary>
    public const string BankAck = "BANK_ACK";

    /// <summary>Sovereign orchestration manifest (Eternal Dragon Kingdom + Emperor Satoshi).</summary>
    public const string Orchestration = "ORCHESTRATION";

    /// <summary>Post-ack bank credit posting (settlement-in-transit → beneficiary account).</summary>
    public const string BankCredit = "BANK_CREDIT";

    /// <summary>Presettlement release on terminal failure.</summary>
    public const string PresettlementRelease = "PRESERTTLEMENT_RELEASE";
}

/// <summary>Receipt for one bank-side GL/account posting.</summary>
public sealed class BankSidePostingReceipt
{
    /// <summary>Posting identifier assigned by the posting surface.</summary>
    public required string PostingId { get; init; }

    /// <summary>Posting kind: PRESERTTLEMENT, BANK_CREDIT, PRESERTTLEMENT_RELEASE.</summary>
    public required string Kind { get; init; }

    /// <summary>
    /// Channel the posting landed on: BANK_GL (bank-side GL/account seam) or
    /// KORECHAIN_DLT (approved DLT failover rail). Never claims a channel that
    /// did not return evidence.
    /// </summary>
    public required string Channel { get; init; }

    /// <summary>External posting reference (GL entry id, chain tx hash, provider ref).</summary>
    public required string Reference { get; init; }

    /// <summary>Facility account the posting was drawn from, where the channel reports it.</summary>
    public string? FacilityAccountId { get; init; }

    /// <summary>Settlement-side account credited, where the channel reports it.</summary>
    public string? SettlementAccountId { get; init; }

    public DateTimeOffset PostedAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Presettlement record — the bank-side posting that fronts the settlement
/// position from the infinity/nostro facility before the bank ack cycle.
/// </summary>
public sealed class PresettlementRecord
{
    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }

    /// <summary>Facility account the presettlement is drawn from (infinity/nostro).</summary>
    public required string FacilityAccountId { get; init; }

    /// <summary>Bank-side account credited pending settlement (settlement-in-transit/suspense).</summary>
    public required string SettlementAccountId { get; init; }

    /// <summary>GL posting channel evidence.</summary>
    public required BankSidePostingReceipt Posting { get; init; }

    public DateTimeOffset PresettledAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Bank-issued acknowledgement evidence (pain.002 / camt.054 / MT910 / bank
/// status callback). Only evidence that is bank-issued, carries an evidence
/// reference, and matches the transfer may promote a payment to FINAL.
/// </summary>
public sealed record BankAckEvidence
{
    public required string PaymentId { get; init; }

    /// <summary>Bank-side acknowledgement reference (end-to-end id, uetr, bank ref).</summary>
    public required string BankReference { get; init; }

    /// <summary>
    /// SWIFT UETR cited by the evidence, where the bank message carries one.
    /// The UETR was minted for this exact instruction (beneficiary +
    /// destination included), so evidence bound to it is bound to the same
    /// instruction even when the ack does not restate beneficiary/destination.
    /// </summary>
    public string? Uetr { get; init; }

    /// <summary>Evidence channel: PAIN002, CAMT054, MT910, BANK_STATUS, UETR_STATUS, …</summary>
    public required string Channel { get; init; }

    /// <summary>Acknowledged amount — null only when the evidence does not assert one.</summary>
    public decimal? Amount { get; init; }

    /// <summary>Acknowledged currency — null only when the evidence does not assert one.</summary>
    public string? Currency { get; init; }

    /// <summary>Acknowledged beneficiary id — null only when not asserted.</summary>
    public string? BeneficiaryId { get; init; }

    /// <summary>Acknowledged destination account — null only when not asserted.</summary>
    public string? DestinationAddress { get; init; }

    /// <summary>When the bank issued the acknowledgement.</summary>
    public DateTimeOffset AcknowledgedAtUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Hash/signature reference of the raw bank artifact.</summary>
    public string? EvidenceHash { get; init; }

    /// <summary>True only when the evidence is genuinely bank-issued (not self-asserted).</summary>
    public bool BankIssued { get; init; }

    /// <summary>
    /// Verified at ingest: bank-issued AND carries an evidence reference.
    /// Field matching against the transfer is enforced separately.
    /// </summary>
    public bool Verified { get; init; }

    /// <summary>
    /// Correlates to the transfer without contradicting any asserted field.
    /// Null fields are "not asserted" — they neither prove nor disprove.
    /// </summary>
    public bool Correlates(CanonicalTransfer t) =>
        string.Equals(PaymentId, t.PaymentId, StringComparison.Ordinal) &&
        BankIssued && Verified &&
        (Amount is null || Amount == t.Amount) &&
        (Currency is null || string.Equals(Currency, t.Currency, StringComparison.OrdinalIgnoreCase)) &&
        (BeneficiaryId is null || string.Equals(BeneficiaryId, t.Beneficiary.BeneficiaryId, StringComparison.Ordinal)) &&
        (DestinationAddress is null || string.Equals(DestinationAddress, t.Destination.Address, StringComparison.Ordinal));

    /// <summary>
    /// Full match required for FINAL promotion: paymentId + amount + currency,
    /// plus EITHER the beneficiary + destination fields asserted and equal,
    /// OR the payment's external reference (UETR) asserted and equal — the
    /// UETR is unique to this instruction, so bank evidence citing it is
    /// bound to the same beneficiary and destination even when the message
    /// does not restate them (e.g. UETR-correlated camt.054/MT910 captures).
    /// </summary>
    public bool MatchesTransfer(CanonicalTransfer t)
    {
        if (!Correlates(t) || Amount != t.Amount ||
            !string.Equals(Currency, t.Currency, StringComparison.OrdinalIgnoreCase))
            return false;

        if (string.Equals(BeneficiaryId, t.Beneficiary.BeneficiaryId, StringComparison.Ordinal) &&
            string.Equals(DestinationAddress, t.Destination.Address, StringComparison.Ordinal))
            return true;

        return !string.IsNullOrWhiteSpace(Uetr) &&
               !string.IsNullOrWhiteSpace(t.ExternalReference) &&
               string.Equals(Uetr, t.ExternalReference, StringComparison.Ordinal);
    }
}

/// <summary>
/// Settlement orchestration manifest — records which sovereign agents were
/// assigned to orchestrate this payment's settlement. Eternal Dragon Kingdom
/// and Emperor Satoshi are assigned on EVERY payment; the manifest is durable
/// settlement evidence, not a claim that an agent acted.
/// </summary>
public sealed class SettlementOrchestrationManifest
{
    /// <summary>Sovereign orchestrators assigned per platform directive.</summary>
    public static readonly string[] SovereignOrchestrators =
        ["eternal-dragon-kingdom", "emperor-satoshi"];

    public required string PaymentId { get; init; }
    public required string CorrelationId { get; init; }

    /// <summary>Orchestrator agent ids assigned to this settlement.</summary>
    public IReadOnlyList<string> Orchestrators { get; init; } = SovereignOrchestrators;

    /// <summary>
    /// How the assignment was delivered: RECORDED (manifest only), EVENT_BUS
    /// (published on the settlement event bus), AGENT_BUS+EVENT_BUS (directed
    /// orchestrator notify accepted upstream AND event-bus published).
    /// Never claims delivery that did not happen.
    /// </summary>
    public required string DeliveryMode { get; init; }

    /// <summary>Upstream directive/receipt references where the bus returned them.</summary>
    public string? DragonDirectiveRef { get; init; }
    public string? SatoshiDirectiveRef { get; init; }

    public DateTimeOffset AssignedAtUtc { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>
/// Detailed outcome resolution for a transfer in RECONCILING — the disposition
/// plus the evidence that produced it, so the forward machine can complete
/// with the same evidence that resolved the outcome.
/// </summary>
public sealed class OutcomeResolution
{
    /// <summary>"SETTLED", "FAILED", or null (still inconclusive).</summary>
    public string? Disposition { get; init; }

    /// <summary>Verified bank-issued ack when the bank ack gate resolved the outcome.</summary>
    public BankAckEvidence? BankAck { get; init; }

    /// <summary>
    /// True when resolution came from authenticated external settlement evidence
    /// (provider-settled outcome, DLT finality) rather than the bank ack path.
    /// </summary>
    public bool ExternalSettlementEvidence { get; init; }

    public string? Detail { get; init; }
}
