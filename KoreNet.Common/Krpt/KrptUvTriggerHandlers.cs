namespace KoreNet.Common.Krpt;

/// <summary>
/// The eight Universal Verification triggers. Each is a thin identity over
/// <see cref="KrptUvHandlerBase"/>; the shared base carries the behaviour so that no single
/// trigger can quietly acquire its own semantics - which in this domain would mean one of them
/// becoming an authority generator.
///
/// All eight accept VALIDATE. KrptUvSourceFoundHandler declares OBSERVE, but the dispatcher
/// short-circuits OBSERVE mode before a handler is reached and the spec-level OBSERVE gate
/// applies only to COMMAND triggers, so it is still reachable under VALIDATE.
/// </summary>
public sealed class KrptUvRequestHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.REQUEST";

    public override string TriggerId => Id;
}

public sealed class KrptUvSourceFoundHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.SOURCE_FOUND";

    public override string TriggerId => Id;
}

public sealed class KrptUvSourceVerifiedHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.SOURCE_VERIFIED";

    public override string TriggerId => Id;
}

public sealed class KrptUvSourceFailedHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.SOURCE_FAILED";

    public override string TriggerId => Id;
}

public sealed class KrptUvCrosscheckHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.CROSSCHECK";

    public override string TriggerId => Id;
}

public sealed class KrptUvQuorumHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.QUORUM";

    public override string TriggerId => Id;
}

public sealed class KrptUvRejectHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.REJECT";

    public override string TriggerId => Id;
}

public sealed class KrptUvExpireHandler(
    KrptTriggerRegistry registry, IKrptUvAuditSink auditSink)
    : KrptUvHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UV.EXPIRE";

    public override string TriggerId => Id;
}
