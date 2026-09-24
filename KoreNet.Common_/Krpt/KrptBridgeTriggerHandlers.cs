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
