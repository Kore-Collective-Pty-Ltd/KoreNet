namespace KoreNet.Common.Krpt;

/// <summary>
/// The seven DQS data-quality triggers. Each is a thin identity over
/// <see cref="KrptDqsHandlerBase"/>; the shared base carries the behaviour so that no single stage
/// of the pipeline can quietly acquire its own semantics.
///
/// Only KrptDqsDataReconcileHandler overrides the accepted mode, because RECONCILE is its own
/// read-only mode - see the base for why the others accept VALIDATE instead.
/// </summary>
public sealed class KrptDqsDataIngestHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.INGEST";

    public override string TriggerId => Id;
}

public sealed class KrptDqsDataValidateHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.VALIDATE";

    public override string TriggerId => Id;
}

public sealed class KrptDqsDataDeduplicateHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.DEDUPLICATE";

    public override string TriggerId => Id;
}

public sealed class KrptDqsDataReconcileHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.RECONCILE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

public sealed class KrptDqsDataQualityAlertHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.QUALITY_ALERT";

    public override string TriggerId => Id;
}

public sealed class KrptDqsDataCorrectHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.CORRECT";

    public override string TriggerId => Id;
}

public sealed class KrptDqsDataSealHandler(
    KrptTriggerRegistry registry, IKrptDqsAuditSink auditSink)
    : KrptDqsHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DQS.DATA.SEAL";

    public override string TriggerId => Id;
}
