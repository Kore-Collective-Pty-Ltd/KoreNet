namespace KoreNet.Common.Krpt;

// One concrete handler per canonical LIQUIDITY trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
// None of them creates, seeds, rebalances, pauses, resumes, withdraws from or reconciles a pool -
// including the three declared CONTROLLED_EXECUTION, which record only that an execution was
// reported elsewhere.

public sealed class KrptLiquidityPoolCreateHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.CREATE";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolValidateHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolSeedHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.SEED";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolRebalanceHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.REBALANCE";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolPauseHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolResumeHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.RESUME";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolWithdrawHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.WITHDRAW";
    public override string TriggerId => Id;
}

public sealed class KrptLiquidityPoolReconcileHandler(KrptTriggerRegistry registry, IKrptLiquidityAuditSink sink)
    : KrptLiquidityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIQUIDITY.POOL.RECONCILE";
    public override string TriggerId => Id;
}
