namespace KoreNet.Clearing.SA.Core.Enums;

public enum ReconState
{
    Pending = 0,
    Matched = 1,
    Mismatched = 2,
    Reconciled = 3,
    Escalated = 4,
    Expired = 5
}

public enum MismatchType
{
    AmountDifference = 0,
    MissingPosting = 1,
    MissingSettlement = 2,
    TimestampDrift = 3,
    CurrencyMismatch = 4,
    DuplicatePosting = 5,
    AccountMismatch = 6,
    RailMismatch = 7
}

public enum MismatchSeverity
{
    Low = 0,
    Medium = 1,
    High = 2,
    Critical = 3
}
