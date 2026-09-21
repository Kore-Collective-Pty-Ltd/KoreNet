namespace KoreNet.Common.Krpt;

// One concrete handler per canonical MONETARY_LEGACY trigger. Behaviour lives in the base;
// these exist so each canonical identity is declared and discoverable in the compiled-handler
// inventory. None of them performs the operation its name describes - REDEEM records that a
// redemption was reported, it does not redeem.

public sealed class KrptMonetaryLegacyRegisterHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyFreezeHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.FREEZE";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyMapHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.MAP";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyMirrorHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.MIRROR";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyReconcileHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyRedeemHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.REDEEM";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyConvertHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.CONVERT";
    public override string TriggerId => Id;
}

/// <summary>
/// The catalog note requires legal authority AND counterparty evidence, and says extinguishment
/// is never inferred. This handler verifies neither, so it records the report and asserts
/// claimExtinguishedByHandler=false.
/// </summary>
public sealed class KrptMonetaryLegacyExtinguishHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.EXTINGUISH";
    public override string TriggerId => Id;
}

/// <summary>Catalog note: records that a burn occurred; does not itself extinguish a claim.</summary>
public sealed class KrptMonetaryLegacyBurnRecordHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.BURN_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptMonetaryLegacyFinalizeHandler(
    KrptTriggerRegistry registry, IKrptMonetaryLegacyAuditSink sink)
    : KrptMonetaryLegacyHandlerBase(registry, sink)
{
    public const string Id = "KRPT.MONETARY.LEGACY.FINALIZE";
    public override string TriggerId => Id;
}
