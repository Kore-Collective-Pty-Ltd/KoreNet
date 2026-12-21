namespace KoreNet.Common.Krpt;

// One concrete handler per canonical EMERGENCY trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptEmergencyGlobalPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.GLOBAL_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyMonetaryPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.MONETARY_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyBridgePauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.BRIDGE_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyMintPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.MINT_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyRedemptionPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.REDEMPTION_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencySwapPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.SWAP_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencySettlementPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.SETTLEMENT_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyBankCorridorPauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.BANK_CORRIDOR_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptEmergencyOraclePauseHandler(KrptTriggerRegistry registry, IKrptEmergencyAuditSink sink)
    : KrptEmergencyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.EMERGENCY.ORACLE_PAUSE";
    public override string TriggerId => Id;
}
