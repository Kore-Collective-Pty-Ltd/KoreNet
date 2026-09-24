namespace KoreNet.Common.Krpt;

// One concrete handler per canonical GRU trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptGruCreateHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.CREATE";
    public override string TriggerId => Id;
}

public sealed class KrptGruValueHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.VALUE";
    public override string TriggerId => Id;
}

public sealed class KrptGruRevalueHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.REVALUE";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegProposeHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegValidateHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegApproveHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.APPROVE";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegActivateHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.ACTIVATE";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegSuspendHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.SUSPEND";
    public override string TriggerId => Id;
}

public sealed class KrptGruPegRestoreHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.PEG.RESTORE";
    public override string TriggerId => Id;
}

public sealed class KrptGruReserveValidateHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.RESERVE.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptGruReserveReconcileHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.RESERVE.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptGruArbitrageDetectHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.ARBITRAGE.DETECT";
    public override string TriggerId => Id;
}

public sealed class KrptGruArbitrageReviewHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.ARBITRAGE.REVIEW";
    public override string TriggerId => Id;
}

public sealed class KrptGruArbitrageExecuteHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.ARBITRAGE.EXECUTE";
    public override string TriggerId => Id;
}

public sealed class KrptGruArbitrageReconcileHandler(KrptTriggerRegistry registry, IKrptGruAuditSink sink)
    : KrptGruHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GRU.ARBITRAGE.RECONCILE";
    public override string TriggerId => Id;
}
