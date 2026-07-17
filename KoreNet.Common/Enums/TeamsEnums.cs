namespace KoreNet.Common.Enums;

/// <summary>
/// Teams event types for KoreNet integration.
/// Used to categorize events published to Teams channels.
/// </summary>
public enum TeamsEventType
{
    /// <summary>Payment limbo detected - received/credited but not posted/visible/spendable</summary>
    PaymentLimboDetected = 0,
    
    /// <summary>Payment state changed</summary>
    PaymentStateChanged = 1,
    
    /// <summary>Case created</summary>
    CaseCreated = 2,
    
    /// <summary>Case updated</summary>
    CaseUpdated = 3,
    
    /// <summary>Case resolved</summary>
    CaseResolved = 4,
    
    /// <summary>Approval requested</summary>
    ApprovalRequested = 5,
    
    /// <summary>Approval completed</summary>
    ApprovalCompleted = 6,
    
    /// <summary>Approval rejected</summary>
    ApprovalRejected = 7,
    
    /// <summary>Escalation initiated</summary>
    EscalationInitiated = 8,
    
    /// <summary>Escalation pack generated</summary>
    EscalationPackGenerated = 9,
    
    /// <summary>Trace requested</summary>
    TraceRequested = 10,
    
    /// <summary>Trace completed</summary>
    TraceCompleted = 11,
    
    /// <summary>Sentinel execution started</summary>
    SentinelExecutionStarted = 12,
    
    /// <summary>Sentinel execution completed</summary>
    SentinelExecutionCompleted = 13,
    
    /// <summary>Sentinel execution failed</summary>
    SentinelExecutionFailed = 14,
    
    /// <summary>Compliance hold applied</summary>
    ComplianceHoldApplied = 15,
    
    /// <summary>Compliance hold released</summary>
    ComplianceHoldReleased = 16,
    
    /// <summary>KRPT trigger activated</summary>
    KrptTriggerActivated = 17,
    
    /// <summary>Bank acknowledgment received</summary>
    BankAckReceived = 18,
    
    /// <summary>Funds now visible</summary>
    FundsVisible = 19,
    
    /// <summary>Funds now spendable</summary>
    FundsSpendable = 20
}

/// <summary>
/// Teams case states for tracking case lifecycle.
/// </summary>
public enum TeamsCaseState
{
    /// <summary>Case is open and active</summary>
    Open = 0,
    
    /// <summary>Awaiting trace results</summary>
    AwaitingTrace = 1,
    
    /// <summary>Awaiting approval from Treasury/Compliance</summary>
    AwaitingApproval = 2,
    
    /// <summary>Approved and ready for execution</summary>
    Approved = 3,
    
    /// <summary>Sentinel execution in progress</summary>
    Executing = 4,
    
    /// <summary>Case resolved successfully</summary>
    Resolved = 5,
    
    /// <summary>Case rejected</summary>
    Rejected = 6,
    
    /// <summary>Case expired without resolution</summary>
    Expired = 7,
    
    /// <summary>Case cancelled by operator</summary>
    Cancelled = 8
}

/// <summary>
/// Payment state milestones for tracking transaction progress.
/// </summary>
public enum PaymentMilestone
{
    /// <summary>Payment executed/initiated</summary>
    Executed = 0,
    
    /// <summary>Payment cleared by originating bank</summary>
    Cleared = 1,
    
    /// <summary>Payment received by beneficiary bank</summary>
    Received = 2,
    
    /// <summary>Payment posted to ledger</summary>
    Posted = 3,
    
    /// <summary>Payment credited to account</summary>
    Credited = 4,
    
    /// <summary>Payment visible in account</summary>
    Visible = 5,
    
    /// <summary>Payment spendable by beneficiary</summary>
    Spendable = 6
}

/// <summary>
/// Severity levels for Teams notifications.
/// </summary>
public enum TeamsSeverity
{
    /// <summary>Informational message</summary>
    Info = 0,
    
    /// <summary>Warning - requires attention</summary>
    Warn = 1,
    
    /// <summary>Critical - immediate action required</summary>
    Critical = 2
}

/// <summary>
/// Teams RBAC roles mapped from Azure AD groups.
/// </summary>
public enum TeamsRbacRole
{
    /// <summary>Operator - can create cases, run trace, generate packs, escalate</summary>
    Operator = 0,
    
    /// <summary>Treasury Exec Approver - can approve/reject treasury-related actions</summary>
    ApproverTreasury = 1,
    
    /// <summary>Compliance Exec Approver - can approve/reject compliance-related actions</summary>
    ApproverCompliance = 2,
    
    /// <summary>Sentinel Executor - can execute releases after dual approval + LICK verification</summary>
    SentinelExecutor = 3,
    
    /// <summary>Admin - full access to all Teams integration features</summary>
    Admin = 4,
    
    /// <summary>Viewer - read-only access to cases and status</summary>
    Viewer = 5
}

/// <summary>
/// Teams approval status for tracking approval workflow.
/// </summary>
public enum TeamsApprovalStatus
{
    /// <summary>Approval pending</summary>
    Pending = 0,
    
    /// <summary>Approval granted</summary>
    Approved = 1,
    
    /// <summary>Approval rejected</summary>
    Rejected = 2,
    
    /// <summary>Approval expired</summary>
    Expired = 3
}

/// <summary>
/// Teams approval decision for individual approver votes.
/// </summary>
public enum TeamsApprovalDecision
{
    /// <summary>Approve the action</summary>
    Approve = 0,
    
    /// <summary>Reject the action</summary>
    Reject = 1
}

/// <summary>
/// Teams action types for bot commands and card actions.
/// </summary>
public enum TeamsActionType
{
    /// <summary>Trace action - generate trace bundle</summary>
    Trace = 0,
    
    /// <summary>Escalate action - generate and route escalation pack</summary>
    Escalate = 1,
    
    /// <summary>Approve action - approve a pending request</summary>
    Approve = 2,
    
    /// <summary>Reject action - reject a pending request</summary>
    Reject = 3,
    
    /// <summary>Execute action - execute Sentinel release</summary>
    Execute = 4,
    
    /// <summary>Release action - initiate release workflow</summary>
    Release = 5,
    
    /// <summary>Case action - view case details</summary>
    Case = 6
}

/// <summary>
/// Bank identifiers for channel routing.
/// </summary>
public enum BankIdentifier
{
    /// <summary>First National Bank</summary>
    FNB = 0,
    
    /// <summary>Capitec Bank</summary>
    Capitec = 1,
    
    /// <summary>ABSA Bank</summary>
    ABSA = 2,
    
    /// <summary>Standard Bank</summary>
    StandardBank = 3,
    
    /// <summary>Nedbank</summary>
    Nedbank = 4,
    
    /// <summary>Investec</summary>
    Investec = 5,
    
    /// <summary>TymeBank</summary>
    TymeBank = 6,
    
    /// <summary>Discovery Bank</summary>
    DiscoveryBank = 7,
    
    /// <summary>African Bank</summary>
    AfricanBank = 8,
    
    /// <summary>Bidvest Bank</summary>
    BidvestBank = 9,
    
    /// <summary>Generic/Unknown bank</summary>
    Other = 99
}

/// <summary>
/// Teams channel categories for routing.
/// </summary>
public enum TeamsChannelCategory
{
    /// <summary>KoreNet Operations channel</summary>
    KoreNetOps = 0,
    
    /// <summary>KoreNet Treasury channel</summary>
    KoreNetTreasury = 1,
    
    /// <summary>KoreNet Compliance channel</summary>
    KoreNetCompliance = 2,
    
    /// <summary>Bank Escalations (generic)</summary>
    BankEscalations = 3,
    
    /// <summary>Bank-specific escalation channel</summary>
    BankSpecificEscalation = 4
}
