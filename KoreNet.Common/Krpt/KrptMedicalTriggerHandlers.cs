namespace KoreNet.Common.Krpt;

/// <summary>
/// The six MEDICAL triggers. Each is a thin identity over <see cref="KrptMedicalHandlerBase"/>; the
/// shared base carries the behaviour so that no single step of a claim can quietly acquire its own
/// treatment of health data.
///
/// Only KrptMedicalReconciliationHandler overrides the accepted mode, because RECONCILE is its own
/// read-only mode - see the base for why the others accept VALIDATE instead.
/// </summary>
public sealed class KrptMedicalAuthorizationHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.AUTHORIZATION";

    public override string TriggerId => Id;
}

public sealed class KrptMedicalClaimHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.CLAIM";

    public override string TriggerId => Id;
}

public sealed class KrptMedicalCoverageHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.COVERAGE";

    public override string TriggerId => Id;
}

public sealed class KrptMedicalIdentityHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.IDENTITY";

    public override string TriggerId => Id;
}

/// <summary>
/// The step where a provider is paid: CRITICAL, a CONTROLLED_EXECUTION command under MAKER_CHECKER.
/// The base refuses that mode, so this records that a payment step was reported - never that one
/// was made.
/// </summary>
public sealed class KrptMedicalPaymentHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.PAYMENT";

    public override string TriggerId => Id;
}

public sealed class KrptMedicalReconciliationHandler(
    KrptTriggerRegistry registry, IKrptMedicalAuditSink auditSink)
    : KrptMedicalHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.MEDICAL.RECONCILIATION";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}
