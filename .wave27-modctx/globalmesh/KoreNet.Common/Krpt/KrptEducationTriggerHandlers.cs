namespace KoreNet.Common.Krpt;

/// <summary>
/// The six EDUCATION triggers. Each is a thin identity over
/// <see cref="KrptEducationHandlerBase"/>; the shared base carries the behaviour so no single step
/// of a student's record can quietly acquire its own semantics.
///
/// None overrides the accepted mode. Four declare VALIDATE and so accept what they declare; GRANT
/// and PAYMENT declare modes the base refuses.
/// </summary>
public sealed class KrptEducationCredentialHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.CREDENTIAL";

    public override string TriggerId => Id;
}

public sealed class KrptEducationEnrollHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.ENROLL";

    public override string TriggerId => Id;
}

/// <summary>
/// APPROVAL_REQUIRED under MAKER_CHECKER: awarding a grant. The base refuses that mode, so this
/// records that an approval step was reported - never that a grant was awarded.
/// </summary>
public sealed class KrptEducationGrantHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.GRANT";

    public override string TriggerId => Id;
}

public sealed class KrptEducationIdentityHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.IDENTITY";

    public override string TriggerId => Id;
}

/// <summary>
/// The step where money reaches a student or institution: CRITICAL, CONTROLLED_EXECUTION under
/// MAKER_CHECKER, and the only CRITICAL trigger in the domain.
/// </summary>
public sealed class KrptEducationPaymentHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.PAYMENT";

    public override string TriggerId => Id;
}

public sealed class KrptEducationVerifyHandler(
    KrptTriggerRegistry registry, IKrptEducationAuditSink auditSink)
    : KrptEducationHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.EDUCATION.VERIFY";

    public override string TriggerId => Id;
}
