namespace KoreNet.Common.Krpt;

/// <summary>
/// The five DR lifecycle triggers. Each is a thin identity over
/// <see cref="KrptDisasterRecoveryHandlerBase"/>; the shared base carries the behaviour so that no
/// single trigger can quietly acquire its own semantics.
///
/// KRPT.DR.VERIFY and KRPT.DR.RECONCILE are deliberately absent - they declare VALIDATE and
/// RECONCILE respectively and are implemented in KrptRecoveryHandlers, where they compare
/// caller-supplied manifests. These five declare actuating modes and therefore refuse them.
/// </summary>
public sealed class KrptDrSnapshotHandler(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink)
    : KrptDisasterRecoveryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DR.SNAPSHOT";

    public override string TriggerId => Id;
}

public sealed class KrptDrBackupHandler(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink)
    : KrptDisasterRecoveryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DR.BACKUP";

    public override string TriggerId => Id;
}

public sealed class KrptDrFailoverHandler(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink)
    : KrptDisasterRecoveryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DR.FAILOVER";

    public override string TriggerId => Id;
}

public sealed class KrptDrRestoreHandler(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink)
    : KrptDisasterRecoveryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DR.RESTORE";

    public override string TriggerId => Id;
}

public sealed class KrptDrFailbackHandler(
    KrptTriggerRegistry registry, IKrptDisasterRecoveryAuditSink auditSink)
    : KrptDisasterRecoveryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DR.FAILBACK";

    public override string TriggerId => Id;
}
