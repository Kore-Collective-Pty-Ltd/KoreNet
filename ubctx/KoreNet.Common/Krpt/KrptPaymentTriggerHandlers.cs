namespace KoreNet.Common.Krpt;

// One concrete handler per canonical PAYMENT trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptPaymentCreatedHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.CREATED";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentMirrorRequestHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.MIRROR_REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentMirroredHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.MIRRORED";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentMirrorMismatchHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.MIRROR_MISMATCH";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentPostingDetectedHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.POSTING_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentPostingConfirmedHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.POSTING_CONFIRMED";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentPostingDisputedHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.POSTING_DISPUTED";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentSettlementEvidenceHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.SETTLEMENT_EVIDENCE";
    public override string TriggerId => Id;
}

public sealed class KrptPaymentReconciledHandler(KrptTriggerRegistry registry, IKrptPaymentAuditSink sink)
    : KrptPaymentHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PAYMENT.RECONCILED";
    public override string TriggerId => Id;
}
