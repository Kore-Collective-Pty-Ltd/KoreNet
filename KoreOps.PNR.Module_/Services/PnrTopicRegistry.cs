namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Authoritative PNR EventBus topic names (Azure Service Bus).
/// </summary>
public static class PnrTopicRegistry
{
    public const string Ingested = "pnr.ingested";
    public const string Classified = "pnr.classified";
    public const string TicketCreated = "pnr.ticket.created";
    public const string Acknowledged = "pnr.acknowledged";
    public const string Assigned = "pnr.assigned";
    public const string ApprovalRequested = "pnr.approval.requested";
    public const string ApprovalApproved = "pnr.approval.approved";
    public const string ApprovalRejected = "pnr.approval.rejected";
    public const string Executed = "pnr.executed";
    public const string Verified = "pnr.verified";
    public const string AuditComplete = "pnr.audit.complete";
    public const string SlaWarning = "pnr.sla.warning";
    public const string SlaBreached = "pnr.sla.breached";
    public const string PolicyViolation = "pnr.policy.violation";
    public const string GoLiveArmed = "pnr.go_live.armed";
    public const string GoLiveRevoked = "pnr.go_live.revoked";
    public const string KillArmed = "pnr.kill.armed";
    public const string KillRevoked = "pnr.kill.revoked";
    public const string Day1Attested = "pnr.day1.attested";
    public const string Ready = "pnr.ready";
    public const string NotReady = "pnr.not.ready";

    public static IReadOnlyList<string> AllTopics { get; } =
    [
        Ingested, Classified, TicketCreated, Acknowledged, Assigned,
        ApprovalRequested, ApprovalApproved, ApprovalRejected,
        Executed, Verified, AuditComplete, SlaWarning, SlaBreached, PolicyViolation,
        GoLiveArmed, GoLiveRevoked, KillArmed, KillRevoked, Day1Attested, Ready, NotReady
    ];
}
