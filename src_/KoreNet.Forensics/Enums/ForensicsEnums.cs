namespace KoreNet.Forensics.Enums;

/// <summary>
/// Types of forensic events recorded in the append-only ledger.
/// </summary>
public enum ForensicEventType
{
    /// <summary>Funds arrived at destination</summary>
    FundArrival = 0,

    /// <summary>Funds posted to ledger</summary>
    FundPosting = 1,

    /// <summary>Fund visibility state changed</summary>
    FundVisibilityChange = 2,

    /// <summary>Fund spendable state changed</summary>
    FundSpendableChange = 3,

    /// <summary>Internal movement between accounts</summary>
    InternalMovement = 4,

    /// <summary>External transfer initiated or completed</summary>
    ExternalTransfer = 5,

    /// <summary>Posting delay detected</summary>
    PostingDelayDetected = 6,

    /// <summary>Non-posting anomaly detected</summary>
    NonPostingDetected = 7,

    /// <summary>Soft lock applied to funds</summary>
    SoftLockApplied = 8,

    /// <summary>Soft lock removed from funds</summary>
    SoftLockRemoved = 9,

    /// <summary>Availability suppressed</summary>
    AvailabilitySuppressed = 10,

    /// <summary>Availability restored</summary>
    AvailabilityRestored = 11,

    /// <summary>Compliance hold applied</summary>
    ComplianceHold = 12,

    /// <summary>Compliance hold released</summary>
    ComplianceRelease = 13,

    /// <summary>Anomaly detected by Sentinel</summary>
    AnomalyDetected = 14,

    /// <summary>Manual intervention recorded</summary>
    ManualIntervention = 15,

    /// <summary>Evidence captured</summary>
    EvidenceCaptured = 16,

    /// <summary>Escalation triggered</summary>
    EscalationTriggered = 17,

    /// <summary>Human gate requested</summary>
    HumanGateRequested = 18,

    /// <summary>Human gate approved</summary>
    HumanGateApproved = 19
}

/// <summary>
/// Types of evidence bundles that can be generated.
/// </summary>
public enum EvidenceBundleType
{
    /// <summary>Standard evidence bundle</summary>
    Standard = 0,

    /// <summary>Forensic investigation bundle</summary>
    ForensicInvestigation = 1,

    /// <summary>Regulatory submission bundle</summary>
    RegulatorySubmission = 2,

    /// <summary>Court submission bundle</summary>
    CourtSubmission = 3,

    /// <summary>Audit bundle</summary>
    Audit = 4,

    /// <summary>Compliance bundle</summary>
    Compliance = 5
}

/// <summary>
/// Status of evidence bundle generation.
/// </summary>
public enum EvidenceBundleStatus
{
    /// <summary>Bundle generation requested</summary>
    Requested = 0,

    /// <summary>Bundle generation in progress</summary>
    Generating = 1,

    /// <summary>Bundle generated successfully</summary>
    Generated = 2,

    /// <summary>Bundle generation failed</summary>
    Failed = 3,

    /// <summary>Bundle sealed and finalized</summary>
    Sealed = 4,

    /// <summary>Bundle submitted to regulator/court</summary>
    Submitted = 5
}

/// <summary>
/// Types of hash proofs.
/// </summary>
public enum HashProofType
{
    /// <summary>SHA-256 hash</summary>
    SHA256 = 0,

    /// <summary>SHA-384 hash</summary>
    SHA384 = 1,

    /// <summary>SHA-512 hash</summary>
    SHA512 = 2,

    /// <summary>Merkle tree root</summary>
    MerkleRoot = 3,

    /// <summary>Chain hash (linked to previous)</summary>
    ChainHash = 4
}

/// <summary>
/// Severity of forensic events.
/// </summary>
public enum ForensicSeverity
{
    /// <summary>Informational event</summary>
    Info = 0,

    /// <summary>Low severity</summary>
    Low = 1,

    /// <summary>Medium severity</summary>
    Medium = 2,

    /// <summary>High severity</summary>
    High = 3,

    /// <summary>Critical severity</summary>
    Critical = 4
}
