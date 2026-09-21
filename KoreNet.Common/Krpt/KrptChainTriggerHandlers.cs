namespace KoreNet.Common.Krpt;

// One concrete handler per canonical CHAIN trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptChainTransactionSubmittedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.TRANSACTION_SUBMITTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainTransactionAcceptedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.TRANSACTION_ACCEPTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainTransactionRejectedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.TRANSACTION_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainTransactionFinalizedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.TRANSACTION_FINALIZED";
    public override string TriggerId => Id;
}

public sealed class KrptChainBlockProposedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.BLOCK_PROPOSED";
    public override string TriggerId => Id;
}

public sealed class KrptChainBlockAcceptedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.BLOCK_ACCEPTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainBlockFinalizedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.BLOCK_FINALIZED";
    public override string TriggerId => Id;
}

public sealed class KrptChainReorgDetectedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.REORG_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainFinalityConfirmedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.FINALITY_CONFIRMED";
    public override string TriggerId => Id;
}

public sealed class KrptChainFinalityRejectedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.FINALITY_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptChainContractDeployedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.CONTRACT_DEPLOYED";
    public override string TriggerId => Id;
}

public sealed class KrptChainContractUpgradedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.CONTRACT_UPGRADED";
    public override string TriggerId => Id;
}

public sealed class KrptChainContractPausedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.CONTRACT_PAUSED";
    public override string TriggerId => Id;
}

public sealed class KrptChainContractUnpausedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.CONTRACT_UNPAUSED";
    public override string TriggerId => Id;
}

public sealed class KrptChainStateRootChangedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.STATE_ROOT_CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptChainMerkleProofCreatedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.MERKLE_PROOF_CREATED";
    public override string TriggerId => Id;
}

public sealed class KrptChainProofVerifiedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.PROOF_VERIFIED";
    public override string TriggerId => Id;
}

public sealed class KrptChainProofFailedHandler(KrptTriggerRegistry registry, IKrptChainAuditSink sink)
    : KrptChainHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CHAIN.PROOF_FAILED";
    public override string TriggerId => Id;
}
