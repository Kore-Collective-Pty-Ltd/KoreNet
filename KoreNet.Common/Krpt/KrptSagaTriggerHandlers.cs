namespace KoreNet.Common.Krpt;

/// <summary>
/// The five SAGA triggers. Each is a thin identity over <see cref="KrptSagaHandlerBase"/>; the
/// shared base carries the behaviour so no single step of a multi-system operation can quietly
/// acquire its own semantics.
///
/// Only KrptSagaReconcileHandler overrides the accepted mode, because RECONCILE is its own
/// read-only mode - see the base for why the others accept VALIDATE instead.
/// </summary>
public sealed class KrptSagaCompensateHandler(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink)
    : KrptSagaHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.SAGA.COMPENSATE";

    public override string TriggerId => Id;
}

/// <summary>
/// An ALERT declared OBSERVE, and still CRITICAL: a failed saga is one that stopped partway, so the
/// record of it describes systems left inconsistent rather than an operation that simply ended.
/// </summary>
public sealed class KrptSagaFailHandler(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink)
    : KrptSagaHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.SAGA.FAIL";

    public override string TriggerId => Id;
}

/// <summary>
/// The only SAGA trigger authorized OPERATOR, and the only one declaring EMERGENCY_STOP: one person
/// can halt an in-flight multi-system operation. RESUME needs MAKER_CHECKER to start it again.
/// </summary>
public sealed class KrptSagaPauseHandler(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink)
    : KrptSagaHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.SAGA.PAUSE";

    public override string TriggerId => Id;
}

public sealed class KrptSagaReconcileHandler(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink)
    : KrptSagaHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.SAGA.RECONCILE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

public sealed class KrptSagaResumeHandler(
    KrptTriggerRegistry registry, IKrptSagaAuditSink auditSink)
    : KrptSagaHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.SAGA.RESUME";

    public override string TriggerId => Id;
}
