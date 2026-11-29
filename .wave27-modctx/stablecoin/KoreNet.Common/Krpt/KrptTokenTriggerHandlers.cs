namespace KoreNet.Common.Krpt;

// One concrete handler per canonical TOKEN trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory. None
// of them changes supply - see KrptTokenHandlerBase for why a leaf project may not.

public sealed class KrptTokenCreateHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.CREATE";
    public override string TriggerId => Id;
}

public sealed class KrptTokenMintRequestHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.MINT_REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptTokenMintAuthorizedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.MINT_AUTHORIZED";
    public override string TriggerId => Id;
}

/// <summary>Records that a mint was reported by someone else. It does not mint.</summary>
public sealed class KrptTokenMintExecutedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.MINT_EXECUTED";
    public override string TriggerId => Id;
}

public sealed class KrptTokenMintRejectedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.MINT_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptTokenBurnRequestHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.BURN_REQUEST";
    public override string TriggerId => Id;
}

public sealed class KrptTokenBurnAuthorizedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.BURN_AUTHORIZED";
    public override string TriggerId => Id;
}

/// <summary>Records that a burn was reported by someone else. It does not burn.</summary>
public sealed class KrptTokenBurnExecutedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.BURN_EXECUTED";
    public override string TriggerId => Id;
}

public sealed class KrptTokenRedeemRequestHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.REDEEM_REQUEST";
    public override string TriggerId => Id;
}

/// <summary>Records that a redemption was reported. It settles nothing and releases no backing.</summary>
public sealed class KrptTokenRedeemExecutedHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.REDEEM_EXECUTED";
    public override string TriggerId => Id;
}

public sealed class KrptTokenPauseHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.PAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptTokenUnpauseHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.UNPAUSE";
    public override string TriggerId => Id;
}

public sealed class KrptTokenFreezeHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.FREEZE";
    public override string TriggerId => Id;
}

public sealed class KrptTokenUnfreezeHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.UNFREEZE";
    public override string TriggerId => Id;
}

/// <summary>
/// Records that a supply reconciliation was reported. It performs no reconciliation: the domain
/// invariant TOTAL_MINTED - TOTAL_BURNED = CURRENT_SUPPLY needs bound mint/burn history that this
/// project cannot read, so no figure is computed, compared or emitted.
/// </summary>
public sealed class KrptTokenSupplyReconciliationHandler(KrptTriggerRegistry registry, IKrptTokenAuditSink sink)
    : KrptTokenHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TOKEN.SUPPLY_RECONCILIATION";
    public override string TriggerId => Id;
}
