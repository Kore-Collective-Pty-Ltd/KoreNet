namespace KoreNet.Common.Krpt;

// One concrete handler per canonical DEBT trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptDebtRegisterHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptDebtVerifyHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptDebtClassifyHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.CLASSIFY";
    public override string TriggerId => Id;
}

public sealed class KrptDebtMatchHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.MATCH";
    public override string TriggerId => Id;
}

public sealed class KrptDebtSettlementProposeHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.SETTLEMENT.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptDebtSettlementApproveHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.SETTLEMENT.APPROVE";
    public override string TriggerId => Id;
}

public sealed class KrptDebtSettlementExecuteHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.SETTLEMENT.EXECUTE";
    public override string TriggerId => Id;
}

public sealed class KrptDebtSettlementReconcileHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.SETTLEMENT.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptDebtDischargeHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.DISCHARGE";
    public override string TriggerId => Id;
}

public sealed class KrptDebtDisputeHandler(KrptTriggerRegistry registry, IKrptDebtAuditSink sink)
    : KrptDebtHandlerBase(registry, sink)
{
    public const string Id = "KRPT.DEBT.DISPUTE";
    public override string TriggerId => Id;
}
