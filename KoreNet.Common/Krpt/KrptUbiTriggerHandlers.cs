namespace KoreNet.Common.Krpt;

/// <summary>
/// The six UBI triggers. Each is a thin identity over <see cref="KrptUbiHandlerBase"/>; the shared
/// base carries the behaviour so no single step of a recipient's enrolment can quietly acquire its
/// own semantics.
///
/// Only KrptUbiPaymentReconcileHandler overrides the accepted mode, because RECONCILE is its own
/// read-only mode - see the base for why the others accept VALIDATE instead.
/// </summary>
public sealed class KrptUbiEligibilityHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.ELIGIBILITY";

    public override string TriggerId => Id;
}

public sealed class KrptUbiEnrollmentHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.ENROLLMENT";

    public override string TriggerId => Id;
}

/// <summary>
/// The step where a recipient is paid: CRITICAL, CONTROLLED_EXECUTION under MAKER_CHECKER. The base
/// refuses that mode, so this records that a payment step was reported - never that one was made.
/// </summary>
public sealed class KrptUbiPaymentHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.PAYMENT";

    public override string TriggerId => Id;
}

public sealed class KrptUbiPaymentReconcileHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.PAYMENT_RECONCILE";

    public override string TriggerId => Id;

    protected override KrptExecutionMode AcceptedMode => KrptExecutionMode.Reconcile;
}

/// <summary>
/// The counterpart to SUSPEND, and deliberately harder: restoring payments requires MAKER_CHECKER
/// where stopping them needs only an OPERATOR.
/// </summary>
public sealed class KrptUbiRestoreHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.RESTORE";

    public override string TriggerId => Id;
}

/// <summary>
/// The only trigger in this domain authorized OPERATOR rather than MAKER_CHECKER: a single person
/// can stop a recipient's basic income. The base refuses the mode it declares, so nothing here
/// suspends anything - but the asymmetry is why an unsourced SUSPEND envelope is refused outright
/// rather than recorded with a gap.
/// </summary>
public sealed class KrptUbiSuspendHandler(
    KrptTriggerRegistry registry, IKrptUbiAuditSink auditSink)
    : KrptUbiHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.UBI.SUSPEND";

    public override string TriggerId => Id;
}
