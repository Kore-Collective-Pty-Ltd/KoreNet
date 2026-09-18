namespace KoreNet.Common.Krpt;

/// <summary>
/// The seven IFICH rule-evaluation triggers. Each is a thin identity over
/// <see cref="KrptIfichHandlerBase"/>; the shared base carries the behaviour so that no single
/// trigger can quietly acquire its own semantics - which here would mean one of them becoming the
/// gate decision.
///
/// Five declare VALIDATE. KrptIfichBlockHandler declares EMERGENCY_STOP and
/// KrptIfichReleaseHandler declares APPROVAL_REQUIRED; both refuse the mode they declare.
/// </summary>
public sealed class KrptIfichRuleLoadHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.RULE.LOAD";

    public override string TriggerId => Id;
}

public sealed class KrptIfichCheckHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.CHECK";

    public override string TriggerId => Id;
}

public sealed class KrptIfichPassHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.PASS";

    public override string TriggerId => Id;
}

public sealed class KrptIfichFailHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.FAIL";

    public override string TriggerId => Id;
}

public sealed class KrptIfichEscalateHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.ESCALATE";

    public override string TriggerId => Id;
}

public sealed class KrptIfichBlockHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.BLOCK";

    public override string TriggerId => Id;
}

public sealed class KrptIfichReleaseHandler(
    KrptTriggerRegistry registry, IKrptIfichAuditSink auditSink)
    : KrptIfichHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.IFICH.RELEASE";

    public override string TriggerId => Id;
}
