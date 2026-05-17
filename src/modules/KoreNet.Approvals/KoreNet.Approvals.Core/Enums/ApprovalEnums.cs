namespace KoreNet.Approvals.Core.Enums;

public enum ApprovalStatus
{
    Pending = 0,
    Approved = 1,
    Rejected = 2,
    Expired = 3,
    Cancelled = 4
}

public enum ApprovalSubjectType
{
    SuspenseRelease = 0,
    WebhookReplay = 1,
    PolicyChange = 2,
    EscalationAction = 3,
    ComplianceOverride = 4,
    ChannelRefresh = 5,
    SweepExecution = 6,
    TreasurySwiftRequest = 7
}

public enum ApprovalStepAction
{
    Submitted = 0,
    Approved = 1,
    Rejected = 2,
    Delegated = 3,
    TimedOut = 4
}
