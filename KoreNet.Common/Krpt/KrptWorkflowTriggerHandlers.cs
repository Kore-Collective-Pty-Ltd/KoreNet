namespace KoreNet.Common.Krpt;

/// <summary>
/// The eight L.A.U.R.A. workflow triggers. Each is a thin identity over
/// <see cref="KrptWorkflowHandlerBase"/>; the shared base carries the behaviour so that no single
/// trigger can quietly acquire its own semantics.
///
/// Seven declare VALIDATE and accept it. KrptLauraWorkflowApprovalHandler declares
/// APPROVAL_REQUIRED and refuses it - see the base for why that asymmetry is deliberate.
/// </summary>
public sealed class KrptLauraWorkflowStartHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_START";

    public override string TriggerId => Id;
}

public sealed class KrptLauraWorkflowStepHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_STEP";

    public override string TriggerId => Id;
}

public sealed class KrptLauraWorkflowWaitHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_WAIT";

    public override string TriggerId => Id;
}

public sealed class KrptLauraWorkflowApprovalHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_APPROVAL";

    public override string TriggerId => Id;
}

public sealed class KrptLauraWorkflowCompleteHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_COMPLETE";

    public override string TriggerId => Id;
}

public sealed class KrptLauraWorkflowFailedHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.WORKFLOW_FAILED";

    public override string TriggerId => Id;
}

public sealed class KrptLauraNotificationHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.NOTIFICATION";

    public override string TriggerId => Id;
}

public sealed class KrptLauraEscalationHandler(
    KrptTriggerRegistry registry, IKrptWorkflowAuditSink auditSink)
    : KrptWorkflowHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.LAURA.ESCALATION";

    public override string TriggerId => Id;
}
