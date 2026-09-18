namespace KoreNet.Common.Krpt;

/// <summary>
/// The eight GETBACK restitution triggers. Each is a thin identity over
/// <see cref="KrptGetbackHandlerBase"/>; the shared base carries the behaviour so that no single
/// step of a recovery case can quietly acquire its own semantics.
///
/// Only KrptGetbackReconcileHandler overrides the accepted mode, because RECONCILE is its own
/// read-only mode - see the base for why the others accept VALIDATE instead.
/// </summary>
public sealed class KrptGetbackClaimHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.CLAIM";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackVerifyHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.VERIFY";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackEvidenceHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.EVIDENCE";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackReviewHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.REVIEW";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackApproveHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.APPROVE";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackRecoverHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.RECOVER";

    public override string TriggerId => Id;
}

public sealed class KrptGetbackReconcileHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.RECONCILE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

public sealed class KrptGetbackCloseHandler(
    KrptTriggerRegistry registry, IKrptGetbackAuditSink auditSink)
    : KrptGetbackHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.GETBACK.CLOSE";

    public override string TriggerId => Id;
}
