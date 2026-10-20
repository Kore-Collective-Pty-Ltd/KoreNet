namespace KoreNet.Common.Krpt;

/// <summary>
/// The seven CERT certification triggers. Each is a thin identity over
/// <see cref="KrptCertHandlerBase"/>; the shared base carries the behaviour so that no single step
/// of the lifecycle can quietly acquire its own semantics.
///
/// All seven accept VALIDATE and refuse the modes they declare - see the base for why, including
/// why PROPOSE is refused along with the approval modes.
/// </summary>
public sealed class KrptCertRequestHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.REQUEST";

    public override string TriggerId => Id;
}

public sealed class KrptCertValidateHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.VALIDATE";

    public override string TriggerId => Id;
}

public sealed class KrptCertScoreHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.SCORE";

    public override string TriggerId => Id;
}

public sealed class KrptCertApproveHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.APPROVE";

    public override string TriggerId => Id;
}

public sealed class KrptCertRejectHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.REJECT";

    public override string TriggerId => Id;
}

public sealed class KrptCertExpireHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.EXPIRE";

    public override string TriggerId => Id;
}

public sealed class KrptCertRenewHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.RENEW";

    public override string TriggerId => Id;
}

public sealed class KrptCertReviewRequiredHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.REVIEW_REQUIRED";

    public override string TriggerId => Id;
}

public sealed class KrptCertRevokedHandler(
    KrptTriggerRegistry registry, IKrptCertAuditSink auditSink)
    : KrptCertHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.CERT.REVOKED";

    public override string TriggerId => Id;
}
