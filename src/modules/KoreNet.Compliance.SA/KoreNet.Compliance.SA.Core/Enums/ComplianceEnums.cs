namespace KoreNet.Compliance.SA.Core.Enums;

public enum ComplianceFlagType
{
    Edd = 0,
    Aedd = 1,
    SanctionsHold = 2,
    PepReview = 3,
    SuspiciousActivity = 4,
    RegulatoryFreeze = 5,
    CourtOrder = 6,
    InternalReview = 7
}

public enum ComplianceFlagStatus
{
    Active = 0,
    PendingReview = 1,
    Cleared = 2,
    Escalated = 3,
    Expired = 4
}

public enum ComplianceSource
{
    Internal = 0,
    Regulator = 1,
    Bank = 2,
    LawEnforcement = 3,
    CourtOrder = 4,
    Automated = 5
}
