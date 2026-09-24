namespace KoreNet.Common.Krpt;

// One concrete handler per canonical LEDGER_HYDRATION trigger. Behaviour lives in the base;
// these exist so each canonical identity is declared and discoverable in the compiled-handler
// inventory. A trigger named after an import step still only records that one was reported.

public sealed class KrptLedgerHydrationStartHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.START";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationScanHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.SCAN";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationImportHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.IMPORT";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationValidateHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.VALIDATE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationReconcileHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationCommitHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.COMMIT";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationCompleteHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.COMPLETE";
    public override string TriggerId => Id;
}

public sealed class KrptLedgerHydrationFailedHandler(
    KrptTriggerRegistry registry, IKrptLedgerHydrationAuditSink sink)
    : KrptLedgerHydrationHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LEDGER.HYDRATION.FAILED";
    public override string TriggerId => Id;
}
