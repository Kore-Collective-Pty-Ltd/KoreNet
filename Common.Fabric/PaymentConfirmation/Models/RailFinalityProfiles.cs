namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>Payment rails the engine understands. Unknown rails fail closed.</summary>
public enum PaymentRail
{
    Swift,
    Iso20022Pacs,
    Rtgs,
    Ach,
    SepaInstant,
    Internal,
}

/// <summary>
/// Per-rail finality contract: the highest state reachable on this rail and
/// the evidence types accepted on it. A rail whose messages cannot express a
/// state can never reach it — no amount of other evidence substitutes.
/// </summary>
public sealed record RailFinalityProfile(
    PaymentRail Rail,
    FinalityState Ceiling,
    IReadOnlySet<PaymentEvidenceType> AcceptedTypes)
{
    public bool Accepts(PaymentEvidenceType type) => AcceptedTypes.Contains(type);
}

public static class RailFinalityProfiles
{
    /// <summary>
    /// Canonical profiles.
    ///
    /// Swift (FIN/gpi): an Mt103 asserts instructing-bank intent only; gpi
    /// tracking can evidence credit, but beneficiary *availability* is never
    /// provable on SWIFT alone → ceiling SettlementFinalityConfirmed.
    ///
    /// ISO 20022 pacs/camt: full status + account-reporting vocabulary →
    /// ceiling BeneficiaryAvailabilityVerified.
    ///
    /// RTGS: settlement-system evidence reaches settlement finality; no
    /// account-level vocabulary → ceiling SettlementFinalityConfirmed.
    ///
    /// ACH: account posting visible via statements/confirmations →
    /// ceiling BankCreditConfirmed.
    ///
    /// SEPA Instant: instant credit confirmation →
    /// ceiling BeneficiaryAvailabilityVerified.
    ///
    /// Internal: KoreNet-internal flows have no external evidence at all →
    /// ceiling PendingEvidence. An internal rail can never advance.
    /// </summary>
    public static IReadOnlyDictionary<PaymentRail, RailFinalityProfile> All { get; } =
        new Dictionary<PaymentRail, RailFinalityProfile>
        {
            [PaymentRail.Swift] = new(
                PaymentRail.Swift, FinalityState.SettlementFinalityConfirmed,
                new HashSet<PaymentEvidenceType>
                {
                    PaymentEvidenceType.Mt103, PaymentEvidenceType.Mt199,
                    PaymentEvidenceType.Mt910, PaymentEvidenceType.Trck001,
                    PaymentEvidenceType.SwiftGpiStatus,
                    PaymentEvidenceType.BankApiStatus, PaymentEvidenceType.BankStatement,
                    PaymentEvidenceType.PostingConfirmation,
                    PaymentEvidenceType.SettlementSystemEvidence,
                    PaymentEvidenceType.ObserverAttestation,
                    PaymentEvidenceType.ComplianceScreeningEvidence,
                }),
            [PaymentRail.Iso20022Pacs] = new(
                PaymentRail.Iso20022Pacs, FinalityState.BeneficiaryAvailabilityVerified,
                new HashSet<PaymentEvidenceType>
                {
                    PaymentEvidenceType.Pacs002, PaymentEvidenceType.Pacs004,
                    PaymentEvidenceType.Pacs008, PaymentEvidenceType.Camt029,
                    PaymentEvidenceType.Camt053, PaymentEvidenceType.Camt054,
                    PaymentEvidenceType.Camt056, PaymentEvidenceType.BankApiStatus,
                    PaymentEvidenceType.BankStatement, PaymentEvidenceType.PostingConfirmation,
                    PaymentEvidenceType.ObserverAttestation,
                    PaymentEvidenceType.ComplianceScreeningEvidence,
                }),
            [PaymentRail.Rtgs] = new(
                PaymentRail.Rtgs, FinalityState.SettlementFinalityConfirmed,
                new HashSet<PaymentEvidenceType>
                {
                    PaymentEvidenceType.SettlementSystemEvidence,
                    PaymentEvidenceType.PostingConfirmation,
                    PaymentEvidenceType.BankStatement, PaymentEvidenceType.ObserverAttestation,
                    PaymentEvidenceType.ComplianceScreeningEvidence,
                }),
            [PaymentRail.Ach] = new(
                PaymentRail.Ach, FinalityState.BankCreditConfirmed,
                new HashSet<PaymentEvidenceType>
                {
                    PaymentEvidenceType.BankApiStatus, PaymentEvidenceType.BankStatement,
                    PaymentEvidenceType.PostingConfirmation, PaymentEvidenceType.ObserverAttestation,
                    PaymentEvidenceType.ComplianceScreeningEvidence,
                }),
            [PaymentRail.SepaInstant] = new(
                PaymentRail.SepaInstant, FinalityState.BeneficiaryAvailabilityVerified,
                new HashSet<PaymentEvidenceType>
                {
                    PaymentEvidenceType.Pacs002, PaymentEvidenceType.Camt054,
                    PaymentEvidenceType.PostingConfirmation, PaymentEvidenceType.ObserverAttestation,
                    PaymentEvidenceType.ComplianceScreeningEvidence,
                }),
            [PaymentRail.Internal] = new(
                PaymentRail.Internal, FinalityState.PendingEvidence,
                new HashSet<PaymentEvidenceType> { PaymentEvidenceType.ObserverAttestation }),
        };

    /// <summary>
    /// Evidence types that mark a payment terminally rejected/returned on any
    /// rail: pacs.004 (return) is a return message; an observer-attested
    /// RejectionOrReturn observation also terminates.
    /// </summary>
    public static bool IsRejection(PaymentEvidenceType type) =>
        type is PaymentEvidenceType.Pacs004;
}
