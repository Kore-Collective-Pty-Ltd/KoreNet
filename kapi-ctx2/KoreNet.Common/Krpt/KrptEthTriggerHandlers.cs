namespace KoreNet.Common.Krpt;

// One concrete handler per canonical ETH trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptEthTxSubmittedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.TX.SUBMITTED";
    public override string TriggerId => Id;
}

public sealed class KrptEthTxDetectedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.TX.DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptEthTxConfirmedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.TX.CONFIRMED";
    public override string TriggerId => Id;
}

public sealed class KrptEthTxFinalizedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.TX.FINALIZED";
    public override string TriggerId => Id;
}

public sealed class KrptEthTxFailedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.TX.FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptEthContractVerifiedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.CONTRACT.VERIFIED";
    public override string TriggerId => Id;
}

public sealed class KrptEthEventDetectedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.EVENT.DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptEthEventVerifiedHandler(KrptTriggerRegistry registry, IKrptEthAuditSink sink)
    : KrptEthHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ETH.EVENT.VERIFIED";
    public override string TriggerId => Id;
}
