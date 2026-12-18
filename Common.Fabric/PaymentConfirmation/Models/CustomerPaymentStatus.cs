namespace Common.Fabric.PaymentConfirmation.Models;

/// <summary>
/// The status a customer sees for a payment — in APIs, portals and
/// notifications alike. Every value above <see cref="AwaitingBankEvidence"/>
/// is reachable only on validated evidence of the class that status requires.
/// </summary>
public enum CustomerPaymentStatus
{
    AwaitingBankEvidence = 0,
    /// <summary>A transport acknowledgement established delivery to the bank or network.</summary>
    Delivered = 1,
    AcceptedByBank = 2,
    /// <summary>Authenticated bank evidence established posting to the beneficiary account.</summary>
    Posted = 3,
    /// <summary>Authenticated bank evidence established availability of the amount on the account, net of holds.</summary>
    AvailableToSpend = 4,
    Rejected = 10,
    Returned = 11,
    /// <summary>Authenticated evidence contradicts itself; no bank status is asserted until operations resolve it.</summary>
    UnderReview = 12,
}

/// <summary>What a piece of evidence claims about the payment.</summary>
public enum StatusEvidenceSemantic
{
    TransportAcknowledgement,
    BankAcceptance,
    AccountPosting,
    FundsAvailability,
    Rejection,
    Reversal,
    /// <summary>An undifferentiated balance; never establishes posting or availability of a specific payment.</summary>
    BalanceSnapshot,
}

/// <summary>Who produced the evidence. KoreNet-internal records retain their source but never move bank status.</summary>
public enum StatusEvidenceOrigin
{
    Bank,
    Network,
    /// <summary>ULL anchor, oracle broadcast, connector-ledger entry, PCF event — KoreNet's own records.</summary>
    KoreNetInternal,
}

/// <summary>One piece of status evidence with its provenance and correlation.</summary>
public sealed record StatusEvidence(
    string EvidenceId,
    string MessageType,
    StatusEvidenceSemantic Semantic,
    StatusEvidenceOrigin Origin,
    bool Authenticated,
    string Source,
    string? InstructionRef,
    string? Uetr,
    string? AccountId,
    decimal? Amount,
    string? Currency,
    DateTimeOffset ObservedAtUtc,
    string SourceEvidenceRef)
{
    /// <summary>Amount of this credit available to spend after holds (availability evidence only).</summary>
    public decimal? AvailableAmount { get; init; }

    /// <summary>Amount of this credit held by the bank (availability evidence only).</summary>
    public decimal? HeldAmount { get; init; }

    /// <summary>A bank correction replaces the identified earlier evidence.</summary>
    public string? SupersedesEvidenceId { get; init; }
}

/// <summary>
/// Which message types establish which meaning under one bank's contract for
/// one rail. A message type not listed for a semantic never establishes it,
/// whatever the evidence claims. A contract with no availability types cannot
/// attest availability at all.
/// </summary>
public sealed record BankRailEvidenceContract(
    string BankId,
    string Rail,
    IReadOnlySet<string> DeliveryTypes,
    IReadOnlySet<string> AcceptanceTypes,
    IReadOnlySet<string> PostingTypes,
    IReadOnlySet<string> AvailabilityTypes,
    IReadOnlySet<string> RejectionTypes,
    IReadOnlySet<string> ReversalTypes)
{
    public bool AttestsAvailability => AvailabilityTypes.Count > 0;

    public IReadOnlySet<string> TypesFor(StatusEvidenceSemantic semantic) => semantic switch
    {
        StatusEvidenceSemantic.TransportAcknowledgement => DeliveryTypes,
        StatusEvidenceSemantic.BankAcceptance => AcceptanceTypes,
        StatusEvidenceSemantic.AccountPosting => PostingTypes,
        StatusEvidenceSemantic.FundsAvailability => AvailabilityTypes,
        StatusEvidenceSemantic.Rejection => RejectionTypes,
        StatusEvidenceSemantic.Reversal => ReversalTypes,
        _ => new HashSet<string>(),
    };
}

/// <summary>
/// The payment whose status is projected. Historical records may carry a
/// legacy status string; it is shown as unverified and never used to set status.
/// </summary>
public sealed record PaymentStatusSubject(
    string InstructionRef,
    string? Uetr,
    string BeneficiaryAccountId,
    decimal Amount,
    string Currency,
    string? LegacyStatus = null);

public sealed record EvidenceDisposition(string EvidenceId, bool Applied, string Reason);

public sealed record CustomerPaymentStatusView(
    string InstructionRef,
    CustomerPaymentStatus Status,
    string CustomerMessage,
    bool PostingConfirmed,
    bool AvailabilityConfirmed,
    IReadOnlyList<string> SupportingEvidenceRefs,
    IReadOnlyList<string> RetainedInternalEvidenceRefs,
    IReadOnlyList<EvidenceDisposition> Dispositions,
    IReadOnlyList<string> OutstandingConditions,
    string? LegacyStatusUnverified);
