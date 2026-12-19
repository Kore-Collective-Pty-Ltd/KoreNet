namespace KoreNet.Common.Krpt;

/// <summary>
/// The six PAIR triggers. Each is a thin identity over <see cref="KrptPairHandlerBase"/>; the
/// shared base carries the behaviour so no single step of a listing's lifecycle can quietly acquire
/// its own relationship to market access.
///
/// Only KrptPairReconcileHandler overrides the accepted mode. VALIDATE needs no override because
/// the mode it declares is the one the base already accepts.
/// </summary>
public sealed class KrptPairActivateHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.ACTIVATE";

    public override string TriggerId => Id;
}

public sealed class KrptPairCreateHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.CREATE";

    public override string TriggerId => Id;
}

public sealed class KrptPairDeprecateHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.DEPRECATE";

    public override string TriggerId => Id;
}

/// <summary>
/// The only trigger here authorized OPERATOR, and an EMERGENCY_STOP: one person can halt trading on
/// a pair. Cheap to stop, deliberately expensive to open - see KrptPairActivateHandler.
/// </summary>
public sealed class KrptPairPauseHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.PAUSE";

    public override string TriggerId => Id;
}

public sealed class KrptPairReconcileHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.RECONCILE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

public sealed class KrptPairValidateHandler(
    KrptTriggerRegistry registry, IKrptPairAuditSink auditSink)
    : KrptPairHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PAIR.VALIDATE";

    public override string TriggerId => Id;
}
