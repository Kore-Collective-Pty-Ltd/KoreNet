namespace KoreNet.Common.Krpt;

// One concrete handler per canonical SETTLEMENT trigger. Behaviour lives in the base; these
// exist so each canonical identity is declared and discoverable in the compiled-handler
// inventory. A state name here records that a transition was reported, never that it occurred.

public sealed class KrptSettlementNotVisibleHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.NOT_VISIBLE";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementVisibleHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.VISIBLE";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementDependableHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.DEPENDABLE";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementAvailableHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.AVAILABLE";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementSpendableHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.SPENDABLE";
    public override string TriggerId => Id;
}

/// <summary>
/// EXTERNAL_VERIFIED_FACT in the catalog, which is a statement about the evidence tier the
/// transition requires - not a claim that this handler verified it. Nothing here confirms
/// settlement; the boundary is matched against the envelope and then recorded.
/// </summary>
public sealed class KrptSettlementSettledHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.SETTLED";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementReconciledHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.RECONCILED";
    public override string TriggerId => Id;
}

public sealed class KrptSettlementDisputedHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.DISPUTED";
    public override string TriggerId => Id;
}

/// <summary>
/// HUMAN_APPROVAL in the catalog, so the dispatcher refuses it without an approval grant. The
/// handler reverses nothing either way; both controls are required, neither substitutes.
/// </summary>
public sealed class KrptSettlementReversedHandler(KrptTriggerRegistry registry, IKrptSettlementAuditSink sink)
    : KrptSettlementHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SETTLEMENT.REVERSED";
    public override string TriggerId => Id;
}
