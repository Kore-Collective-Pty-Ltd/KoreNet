namespace KoreNet.Payments.SA.Core.Enums;

public enum VisibilityState
{
    NotVisible = 0,
    Visible = 1,
    Dependable = 2,
    Available = 3,
    Spendable = 4
}

public enum TransactionType
{
    Credit = 0,
    Debit = 1,
    Transfer = 2,
    Settlement = 3,
    Reversal = 4,
    Adjustment = 5
}

public enum TransactionStatus
{
    Initiated = 0,
    Pending = 1,
    Processing = 2,
    Clearing = 3,
    Settled = 4,
    Completed = 5,
    Failed = 6,
    Reversed = 7,
    Cancelled = 8
}

public enum ComplianceEventType
{
    KycCheck = 0,
    AmlScreening = 1,
    SanctionsCheck = 2,
    FatfTravelRule = 3,
    SarbValidation = 4,
    FraudDetection = 5,
    RiskAssessment = 6,
    ManualReview = 7,
    Approved = 8,
    Rejected = 9
}

public enum ComplianceOutcome
{
    Passed = 0,
    Failed = 1,
    PendingReview = 2,
    Escalated = 3,
    Overridden = 4,
    NotApplicable = 5
}

public enum ClearingRail
{
    Bankserv = 0,
    Swift = 1,
    RealTimeClearing = 2,
    Eft = 3,
    SameDayClearing = 4,
    Immediate = 5
}

public enum HoldState
{
    None = 0,
    FraudPending = 1,
    AmlHold = 2,
    InternalReview = 3,
    SettlementOnly = 4,
    LedgerPremerge = 5,
    TreasuryRestriction = 6
}
