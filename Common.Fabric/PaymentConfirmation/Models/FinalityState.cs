using Common.Fabric.ObserverNode.Models;

namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>
/// §20 finality chain. Every state past <see cref="PendingEvidence"/> is
/// reachable only on external evidence of the appropriate class — an
/// internal assertion never advances a bank or network state.
/// </summary>
public enum FinalityState
{
    PendingEvidence = 0,
    NetworkConfirmed = 1,
    BankAccepted = 2,
    BankCreditConfirmed = 3,
    SettlementFinalityConfirmed = 4,
    BeneficiaryAvailabilityVerified = 5,
}

public static class FinalityStates
{
    public static int Ordinal(this FinalityState s) => (int)s;

    /// <summary>
    /// Whether an observation classified <paramref name="observed"/> counts as
    /// external evidence at all. A KoreNet projection or an agent self-report
    /// asserts nothing about the outside world — it can never advance any
    /// state past PendingEvidence, regardless of the evidence type it is
    /// labelled with.
    /// </summary>
    public static bool IsExternalClass(ProvenanceClass observed) =>
        observed is ProvenanceClass.BankOriginated or ProvenanceClass.IndependentObserver;

    /// <summary>
    /// Whether <paramref name="type"/> recorded with observed provenance
    /// <paramref name="observed"/> satisfies the evidence gate for
    /// <paramref name="target"/>. Fails closed: internal/self-reported
    /// observations satisfy nothing; bank-side states require bank-originated
    /// evidence; credit states additionally require a credit-implying type.
    /// </summary>
    public static bool EvidenceSatisfies(
        FinalityState target, PaymentEvidenceType type, ProvenanceClass observed)
    {
        if (target == FinalityState.PendingEvidence) return false;
        if (!IsExternalClass(observed)) return false;

        var declared = type.ProvenanceOf();
        return target switch
        {
            // Network acceptance is proven by network-originated messages, or
            // (stronger) a bank-originated record of network outcome.
            FinalityState.NetworkConfirmed =>
                declared is EvidenceProvenanceKind.NetworkOriginated
                    or EvidenceProvenanceKind.BankOriginated,

            // Bank-side states require the bank's own assertion — a network
            // message alone never proves the bank accepted or credited.
            FinalityState.BankAccepted =>
                declared == EvidenceProvenanceKind.BankOriginated,

            FinalityState.BankCreditConfirmed =>
                declared == EvidenceProvenanceKind.BankOriginated
                    && type.ImpliesBeneficiaryCredit(),

            // Settlement-system evidence is the settlement system's own
            // assertion (network class) — it qualifies alongside bank records.
            FinalityState.SettlementFinalityConfirmed =>
                declared == EvidenceProvenanceKind.BankOriginated
                    || type == PaymentEvidenceType.SettlementSystemEvidence,

            // Beneficiary availability is account-level: bank-originated and
            // credit-implying only. Mt103/gpi status never proves it.
            FinalityState.BeneficiaryAvailabilityVerified =>
                declared == EvidenceProvenanceKind.BankOriginated
                    && type.ImpliesBeneficiaryCredit(),

            _ => false,
        };
    }
}

/// <summary>One recorded advancement in the finality chain.</summary>
public sealed record FinalityAdvancement(
    FinalityState From,
    FinalityState To,
    PaymentEvidenceType EvidenceType,
    string EvidenceRef,
    string AssertingParty,
    DateTimeOffset OccurredAtUtc);
