namespace KoreNet.Common.Krpt;

// One concrete handler per canonical LEDGER_MERGE trigger. Behaviour lives in the base; these
// exist so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptLedgerMergeProposeHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.PROPOSE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeValidateHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeConflictHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.CONFLICT";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeResolveHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.RESOLVE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeApproveHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.APPROVE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeCommitHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.COMMIT";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeReconcileHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerMergeCompleteHandler(KrptTriggerRegistry registry, IKrptLedgerMergeAuditSink sink)
    : KrptLedgerMergeHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.MERGE.COMPLETE";
    public override string TriggerId => Id;
}
