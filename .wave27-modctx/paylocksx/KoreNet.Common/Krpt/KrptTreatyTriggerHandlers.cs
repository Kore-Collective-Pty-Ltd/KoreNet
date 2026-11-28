namespace KoreNet.Common.Krpt;

// One concrete handler per canonical TREATY trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptTreatyDraftHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.DRAFT";
    public override string TriggerId => Id;
}

public sealed class KrptTreatyReviewHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.REVIEW";
    public override string TriggerId => Id;
}

public sealed class KrptTreatyApprovalHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.APPROVAL";
    public override string TriggerId => Id;
}

public sealed class KrptTreatySignHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.SIGN";
    public override string TriggerId => Id;
}

public sealed class KrptTreatyRatifyHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.RATIFY";
    public override string TriggerId => Id;
}

public sealed class KrptTreatyEffectiveHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.EFFECTIVE";
    public override string TriggerId => Id;
}

public sealed class KrptTreatySuspendHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.SUSPEND";
    public override string TriggerId => Id;
}

public sealed class KrptTreatyTerminateHandler(KrptTriggerRegistry registry, IKrptTreatyAuditSink sink)
    : KrptTreatyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREATY.TERMINATE";
    public override string TriggerId => Id;
}
