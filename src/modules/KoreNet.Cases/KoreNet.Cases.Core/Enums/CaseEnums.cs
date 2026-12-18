namespace KoreNet.Cases.Core.Enums;

public enum CaseType
{
    PostingDelayBank = 0,
    DataIntegrityError = 1,
    ComplianceEscalation = 2,
    GlSuspenseReview = 3,
    BankReturn = 4,
    ChannelSyncFailure = 5,
    TreasuryLimit = 6,
    ClearingMismatch = 7,
    ManualReview = 8
}

public enum CaseSeverity
{
    Low = 0,
    Medium = 1,
    High = 2,
    Critical = 3
}

public enum CaseStatus
{
    Open = 0,
    InProgress = 1,
    PendingEvidence = 2,
    Escalated = 3,
    Resolved = 4,
    Closed = 5
}

public enum CaseEventType
{
    Created = 0,
    Assigned = 1,
    EvidenceAdded = 2,
    Escalated = 3,
    StatusChanged = 4,
    CommentAdded = 5,
    EvidencePackGenerated = 6,
    Resolved = 7,
    Closed = 8,
    SlaBreach = 9,
    BankPostingEscalated = 10
}
