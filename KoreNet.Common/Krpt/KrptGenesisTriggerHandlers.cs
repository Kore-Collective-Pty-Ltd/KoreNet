namespace KoreNet.Common.Krpt;

// One concrete handler per canonical GENESIS trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
// Every one of these triggers is gated (QUORUM or HUMAN_APPROVAL), so none is reachable through
// the dispatcher without an approval the dispatcher itself validates.

public sealed class KrptGenesisPrepareHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.PREPARE";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisValidateHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisAuthorizeHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.AUTHORIZE";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisCommitHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.COMMIT";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisFinalizeHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.FINALIZE";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisReconcileHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisVerifyHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.VERIFY";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisFailHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.FAIL";
    public override string TriggerId => Id;
}

public sealed class KrptGenesisRollbackHandler(KrptTriggerRegistry registry, IKrptGenesisAuditSink sink)
    : KrptGenesisHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GENESIS.ROLLBACK";
    public override string TriggerId => Id;
}
