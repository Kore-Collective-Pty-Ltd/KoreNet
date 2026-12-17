namespace KoreNet.Common.Krpt;

// One concrete handler per canonical ACB trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.
//
// The names describe what is recorded, not what is done. KrptAcbSettlementHandler records that a
// clearing settlement was REPORTED; it settles nothing, and KrptAcbSuspendHandler suspends nobody.

public sealed class KrptAcbParticipantRegisterHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.PARTICIPANT.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptAcbParticipantVerifyHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.PARTICIPANT.VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptAcbClearingRequestHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.CLEARING.REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptAcbClearingAcceptHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.CLEARING.ACCEPT";
    public override string TriggerId => Id;
}

public sealed class KrptAcbClearingRejectHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.CLEARING.REJECT";
    public override string TriggerId => Id;
}

public sealed class KrptAcbNettingHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.NETTING";
    public override string TriggerId => Id;
}

public sealed class KrptAcbSettlementHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.SETTLEMENT";
    public override string TriggerId => Id;
}

public sealed class KrptAcbReconciliationHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.RECONCILIATION";
    public override string TriggerId => Id;
}

public sealed class KrptAcbLiquidityHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.LIQUIDITY";
    public override string TriggerId => Id;
}

public sealed class KrptAcbDisputeHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.DISPUTE";
    public override string TriggerId => Id;
}

public sealed class KrptAcbSuspendHandler(KrptTriggerRegistry registry, IKrptAcbAuditSink sink)
    : KrptAcbHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ACB.SUSPEND";
    public override string TriggerId => Id;
}
