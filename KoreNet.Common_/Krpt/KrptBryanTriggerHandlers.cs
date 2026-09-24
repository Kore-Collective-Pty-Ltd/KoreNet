namespace KoreNet.Common.Krpt;

/// <summary>
/// The eight BRYAN advisory triggers. Each is a thin identity over
/// <see cref="KrptBryanHandlerBase"/>; the shared base carries the behaviour so that no single step
/// of the advisory layer can quietly acquire its own semantics - which, in a domain whose whole
/// constraint is that it cannot bypass policy controls, is the point.
///
/// None overrides the accepted mode. All eight accept VALIDATE and refuse what they declare.
/// </summary>
public sealed class KrptBryanAnalyzeHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.ANALYZE";

    public override string TriggerId => Id;
}

public sealed class KrptBryanAnomalyHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.ANOMALY";

    public override string TriggerId => Id;
}

public sealed class KrptBryanEscalateHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.ESCALATE";

    public override string TriggerId => Id;
}

/// <summary>
/// CRITICAL, and an ALERT rather than an EVENT. The name is the hazard: a record of
/// EXECUTION_BLOCKED must not read as an execution having been stopped, because nothing in this
/// path can stop one. The base emits executionBlockedByHandler=false for exactly that reason.
/// </summary>
public sealed class KrptBryanExecutionBlockedHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.EXECUTION_BLOCKED";

    public override string TriggerId => Id;
}

/// <summary>
/// CRITICAL, and PROPOSE. A proposal to execute is not an execution; the distinction is the only
/// thing separating the advisory layer from the thing it advises.
/// </summary>
public sealed class KrptBryanExecutionProposalHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.EXECUTION_PROPOSAL";

    public override string TriggerId => Id;
}

/// <summary>
/// The domain's constraint stated literally. This is the only BRYAN trigger declaring
/// APPROVAL_REQUIRED under HUMAN_APPROVAL authorization, and the base refuses that mode: a handler
/// that ran on it would BE the approval, which is precisely the silent bypass of a policy control
/// the catalog forbids. It records that a human approval was called for - never that one was given.
/// </summary>
public sealed class KrptBryanHumanApprovalRequiredHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.HUMAN_APPROVAL_REQUIRED";

    public override string TriggerId => Id;
}

public sealed class KrptBryanRecommendHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.RECOMMEND";

    public override string TriggerId => Id;
}

public sealed class KrptBryanRiskAssessHandler(
    KrptTriggerRegistry registry, IKrptBryanAuditSink auditSink)
    : KrptBryanHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.BRYAN.RISK_ASSESS";

    public override string TriggerId => Id;
}
