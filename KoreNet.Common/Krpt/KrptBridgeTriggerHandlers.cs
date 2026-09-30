namespace KoreNet.Common.Krpt;

// One concrete handler per canonical BRIDGE trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
//
// The names describe what is recorded, not what is done. KrptBridgeTransferLockHandler records
// that a source-chain lock was REPORTED; it does not lock anything.

public sealed class KrptBridgeRegisterHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeConnectHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.CONNECT";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeDisconnectHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.DISCONNECT";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferProposeHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferValidateHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferLockHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.LOCK";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferMintHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.MINT";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferBurnHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.BURN";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferReleaseHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.RELEASE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferCompleteHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.COMPLETE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeTransferFailedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.TRANSFER.FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeReconcileHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeBankConnectedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.BANK.CONNECTED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeBankDegradedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.BANK.DEGRADED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeBankDisconnectedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.BANK.DISCONNECTED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeMessageFailedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.MESSAGE.FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeMessageReceivedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.MESSAGE.RECEIVED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeMessageRejectedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.MESSAGE.REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeMessageRoutedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.MESSAGE.ROUTED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeMessageValidatedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.MESSAGE.VALIDATED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeNodeDegradedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.NODE.DEGRADED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeNodeOfflineHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.NODE.OFFLINE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeNodeOnlineHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.NODE.ONLINE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeNodeRegisteredHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.NODE.REGISTERED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeReconciliationBreakHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.RECONCILIATION.BREAK";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeReconciliationResolvedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.RECONCILIATION.RESOLVED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeRouteAvailableHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.ROUTE.AVAILABLE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeRouteFailedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.ROUTE.FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeRouteUnavailableHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.ROUTE.UNAVAILABLE";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeSettlementExceptionHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.SETTLEMENT.EXCEPTION";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeSettlementRequestedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.SETTLEMENT.REQUESTED";
    public override string TriggerId => Id;
}

public sealed class KrptBridgeSettlementStatusChangedHandler(KrptTriggerRegistry registry, IKrptBridgeAuditSink sink)
    : KrptBridgeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BRIDGE.SETTLEMENT.STATUS_CHANGED";
    public override string TriggerId => Id;
}
