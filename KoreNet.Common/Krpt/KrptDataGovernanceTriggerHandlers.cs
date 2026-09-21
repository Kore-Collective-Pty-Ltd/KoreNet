namespace KoreNet.Common.Krpt;

/// <summary>
/// The five DATA policy triggers. Each is a thin identity over
/// <see cref="KrptDataGovernanceHandlerBase"/>; the shared base carries the behaviour so that no
/// single trigger can quietly acquire its own semantics.
///
/// KRPT.DATA.RETENTION is deliberately absent - it declares VALIDATE and is implemented in
/// KrptRetentionHandler, where it evaluates a retention policy without disposing of anything.
/// These five declare actuating modes and therefore refuse them.
/// </summary>
public sealed class KrptDataArchiveHandler(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink)
    : KrptDataGovernanceHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DATA.ARCHIVE";

    public override string TriggerId => Id;
}

public sealed class KrptDataRestoreHandler(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink)
    : KrptDataGovernanceHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DATA.RESTORE";

    public override string TriggerId => Id;
}

public sealed class KrptDataLegalHoldHandler(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink)
    : KrptDataGovernanceHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DATA.LEGAL_HOLD";

    public override string TriggerId => Id;
}

public sealed class KrptDataAccessRequestHandler(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink)
    : KrptDataGovernanceHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DATA.ACCESS_REQUEST";

    public override string TriggerId => Id;
}

public sealed class KrptDataRedactionHandler(
    KrptTriggerRegistry registry, IKrptDataGovernanceAuditSink auditSink)
    : KrptDataGovernanceHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DATA.REDACTION";

    public override string TriggerId => Id;
}
