namespace KoreNet.Common.Krpt;

/// <summary>
/// The seven NOTIFY fan-out triggers. Each is a thin identity over
/// <see cref="KrptNotifyHandlerBase"/>; the shared base carries the behaviour so that no single
/// channel can quietly acquire its own semantics.
///
/// Six declare CONTROLLED_EXECUTION and KrptNotifyRegulatoryHandler declares APPROVAL_REQUIRED;
/// all seven refuse the mode they declare - see the base for why.
/// </summary>
public sealed class KrptNotifyEmailHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.EMAIL";

    public override string TriggerId => Id;
}

public sealed class KrptNotifySmsHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.SMS";

    public override string TriggerId => Id;
}

public sealed class KrptNotifyPushHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.PUSH";

    public override string TriggerId => Id;
}

public sealed class KrptNotifyWebhookHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.WEBHOOK";

    public override string TriggerId => Id;
}

public sealed class KrptNotifyDashboardHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.DASHBOARD";

    public override string TriggerId => Id;
}

public sealed class KrptNotifyRegulatoryHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.REGULATORY";

    public override string TriggerId => Id;
}

public sealed class KrptNotifyEscalationHandler(
    KrptTriggerRegistry registry, IKrptNotifyAuditSink auditSink)
    : KrptNotifyHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.NOTIFY.ESCALATION";

    public override string TriggerId => Id;
}
