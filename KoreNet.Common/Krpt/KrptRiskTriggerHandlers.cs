namespace KoreNet.Common.Krpt;

/// <summary>
/// The four RISK classification triggers. Each is a thin identity over
/// <see cref="KrptRiskHandlerBase"/>; the shared base carries the behaviour so that no single
/// severity can quietly acquire its own semantics.
///
/// All four declare VALIDATE and accept it. CRITICAL is an ESCALATION rather than a POLICY, but
/// escalating is something the risk engine does - the handler only records that it reported one.
/// </summary>
public sealed class KrptRiskLowHandler(
    KrptTriggerRegistry registry, IKrptRiskAuditSink auditSink)
    : KrptRiskHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RISK.LOW";

    public override string TriggerId => Id;
}

public sealed class KrptRiskMediumHandler(
    KrptTriggerRegistry registry, IKrptRiskAuditSink auditSink)
    : KrptRiskHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RISK.MEDIUM";

    public override string TriggerId => Id;
}

public sealed class KrptRiskHighHandler(
    KrptTriggerRegistry registry, IKrptRiskAuditSink auditSink)
    : KrptRiskHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RISK.HIGH";

    public override string TriggerId => Id;
}

public sealed class KrptRiskCriticalHandler(
    KrptTriggerRegistry registry, IKrptRiskAuditSink auditSink)
    : KrptRiskHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.RISK.CRITICAL";

    public override string TriggerId => Id;
}
