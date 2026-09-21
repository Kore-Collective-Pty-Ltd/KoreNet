namespace KoreNet.Common.Krpt;

// One concrete handler per canonical TREASURY trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
// None of them mints, allocates, verifies a reserve or reconciles - including the two named
// EXECUTE, which record only that an execution was reported elsewhere.

public sealed class KrptTreasuryAccountRegisterHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ACCOUNT_REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryAccountVerifyHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ACCOUNT_VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryBalanceSnapshotHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.BALANCE_SNAPSHOT";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryReserveRegisterHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.RESERVE_REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryReserveVerifyHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.RESERVE_VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryAllocationProposeHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ALLOCATION.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryAllocationApproveHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ALLOCATION.APPROVE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryAllocationExecuteHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ALLOCATION.EXECUTE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryAllocationReconcileHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.ALLOCATION.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryMintProposeHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.MINT.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryMintAuthorizeHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.MINT.AUTHORIZE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryMintExecuteHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.MINT.EXECUTE";
    public override string TriggerId => Id;
}

public sealed class KrptTreasuryMintReconcileHandler(KrptTriggerRegistry registry, IKrptTreasuryAuditSink sink)
    : KrptTreasuryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TREASURY.MINT.RECONCILE";
    public override string TriggerId => Id;
}
