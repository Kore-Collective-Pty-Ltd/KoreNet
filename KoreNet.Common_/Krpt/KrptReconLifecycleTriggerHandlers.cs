namespace KoreNet.Common.Krpt;

/// <summary>
/// The six observational RECON triggers. MATCH and MISMATCH are not here: they are evaluative and
/// request-scoped, and live in KoreReconcile.Core.Validation.
///
/// Three of these declare RECONCILE and so accept their own read-only mode; SCAN, RESOLVE and
/// APPROVE declare OBSERVE, PROPOSE and APPROVAL_REQUIRED respectively and refuse them.
/// </summary>
public sealed class KrptReconApproveHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.APPROVE";

    public override string TriggerId => Id;
}

public sealed class KrptReconCompleteHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.COMPLETE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

/// <summary>CRITICAL, and an ESCALATION: the step that says a break needs a human.</summary>
public sealed class KrptReconExceptionHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.EXCEPTION";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

/// <summary>
/// PROPOSE under OPERATOR. A proposed resolution is not a resolution - the base refuses PROPOSE so
/// the handler cannot become the fix for a break it never measured.
/// </summary>
public sealed class KrptReconResolveHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.RESOLVE";

    public override string TriggerId => Id;
}

public sealed class KrptReconScanHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.SCAN";

    public override string TriggerId => Id;
}

public sealed class KrptReconStartHandler(
    KrptTriggerRegistry registry, IKrptReconLifecycleAuditSink auditSink)
    : KrptReconLifecycleHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RECON.START";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}
