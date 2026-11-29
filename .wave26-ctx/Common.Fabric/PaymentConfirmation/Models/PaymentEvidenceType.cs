namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>
/// Payment evidence message/channel types. Every type carries a provenance
/// classification (<see cref="EvidenceProvenanceKind"/>) and a credit-implication
/// flag; neither is negotiable per call-site — an Mt103 is network evidence
/// that can never prove beneficiary credit on its own.
/// </summary>
public enum PaymentEvidenceType
{
    Mt103,
    Mt199,
    Mt910,
    Pacs002,
    Pacs004,
    Pacs008,
    Camt029,
    Camt053,
    Camt054,
    Camt056,
    Trck001,
    SwiftGpiStatus,
    BankApiStatus,
    BankStatement,
    PostingConfirmation,
    SettlementSystemEvidence,
    ObserverAttestation,

    /// <summary>
    /// A bank/authority attestation that compliance screening (sanctions, AML,
    /// regulatory hold checks) was completed for the payment. The asserting
    /// institution's own claim — never KoreNet's.
    /// </summary>
    ComplianceScreeningEvidence,
}

/// <summary>Who actually asserts the evidence — provenance, not payload.</summary>
public enum EvidenceProvenanceKind
{
    /// <summary>The debtor/creditor bank or clearing system itself.</summary>
    BankOriginated,
    /// <summary>A payment network / rail (SWIFT, clearing, settlement system).</summary>
    NetworkOriginated,
    /// <summary>KoreNet-internal observation — never bank evidence.</summary>
    Internal,
}

public static class PaymentEvidenceClassification
{
    /// <summary>
    /// Provenance kind for each evidence type. Bank-originated types assert
    /// bank state; network types assert rail state; internal asserts nothing
    /// about the outside world.
    /// </summary>
    public static EvidenceProvenanceKind ProvenanceOf(this PaymentEvidenceType t) => t switch
    {
        PaymentEvidenceType.BankApiStatus
            or PaymentEvidenceType.BankStatement
            or PaymentEvidenceType.PostingConfirmation
            or PaymentEvidenceType.Mt910
            or PaymentEvidenceType.Camt053
            or PaymentEvidenceType.Camt054
            or PaymentEvidenceType.Camt029
            or PaymentEvidenceType.ComplianceScreeningEvidence => EvidenceProvenanceKind.BankOriginated,

        PaymentEvidenceType.Mt103
            or PaymentEvidenceType.Mt199
            or PaymentEvidenceType.Pacs002
            or PaymentEvidenceType.Pacs004
            or PaymentEvidenceType.Pacs008
            or PaymentEvidenceType.Camt056
            or PaymentEvidenceType.Trck001
            or PaymentEvidenceType.SwiftGpiStatus
            or PaymentEvidenceType.SettlementSystemEvidence => EvidenceProvenanceKind.NetworkOriginated,

        _ => EvidenceProvenanceKind.Internal,
    };

    /// <summary>
    /// Whether the type, alone, can assert beneficiary credit. Only account-level
    /// evidence (statement posting, credit advice, explicit bank posting
    /// confirmation) qualifies — payment-instruction and status messages do not.
    /// </summary>
    public static bool ImpliesBeneficiaryCredit(this PaymentEvidenceType t) => t switch
    {
        PaymentEvidenceType.BankStatement
            or PaymentEvidenceType.PostingConfirmation
            or PaymentEvidenceType.Mt910
            or PaymentEvidenceType.Camt054 => true,
        _ => false,
    };

    /// <summary>Whether the type is usable to advance a bank-side finality state.</summary>
    public static bool IsExternalEvidence(this PaymentEvidenceType t) =>
        t.ProvenanceOf() is EvidenceProvenanceKind.BankOriginated or EvidenceProvenanceKind.NetworkOriginated;
}
