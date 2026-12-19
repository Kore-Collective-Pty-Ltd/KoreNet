namespace KoreNet.Common.Krpt;

// One concrete handler per canonical CORRIDOR trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptCorridorCreateHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.CREATE";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorParticipantAddHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.PARTICIPANT_ADD";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorParticipantVerifyHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.PARTICIPANT_VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorRouteValidateHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.ROUTE_VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorLiquidityCheckHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.LIQUIDITY_CHECK";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorPilotStartHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.PILOT_START";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorPilotPauseHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.PILOT_PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorPilotCompleteHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.PILOT_COMPLETE";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorLiveHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.LIVE";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorSuspendHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.SUSPEND";
    public override string TriggerId => Id;
}

public sealed class KrptCorridorReconcileHandler(KrptTriggerRegistry registry, IKrptCorridorAuditSink sink)
    : KrptCorridorHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CORRIDOR.RECONCILE";
    public override string TriggerId => Id;
}
