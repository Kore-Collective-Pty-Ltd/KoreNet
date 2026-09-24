namespace KoreNet.Common.Krpt;

// One concrete handler per canonical SWAP trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptSwapQuoteHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.QUOTE";
    public override string TriggerId => Id;
}

public sealed class KrptSwapRequestHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptSwapRiskCheckHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.RISK_CHECK";
    public override string TriggerId => Id;
}

public sealed class KrptSwapAuthorizeHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.AUTHORIZE";
    public override string TriggerId => Id;
}

public sealed class KrptSwapExecuteHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.EXECUTE";
    public override string TriggerId => Id;
}

public sealed class KrptSwapSettleHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.SETTLE";
    public override string TriggerId => Id;
}

public sealed class KrptSwapReconcileHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptSwapReverseHandler(KrptTriggerRegistry registry, IKrptSwapAuditSink sink)
    : KrptSwapHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SWAP.REVERSE";
    public override string TriggerId => Id;
}
