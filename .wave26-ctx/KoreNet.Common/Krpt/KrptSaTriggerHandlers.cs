namespace KoreNet.Common.Krpt;

// One concrete handler per canonical SA trigger. Behaviour lives in the base; these exist so each
// canonical identity is declared and discoverable in the compiled-handler inventory.
//
// The names describe what is recorded, not what is done. KrptSaRemediationRunSweepHandler records
// that a sweep was REQUESTED; it sweeps nothing, and KrptSaCaseEscalateBankPostingHandler tells no
// bank anything.

public sealed class KrptSaRemediationRunTransactionHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.REMEDIATION.RUN_TRANSACTION";
    public override string TriggerId => Id;
}

public sealed class KrptSaRemediationRunSweepHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.REMEDIATION.RUN_SWEEP";
    public override string TriggerId => Id;
}

public sealed class KrptSaCaseOpenHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.CASE.OPEN";
    public override string TriggerId => Id;
}

public sealed class KrptSaCaseEscalateBankPostingHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.CASE.ESCALATE_BANK_POSTING";
    public override string TriggerId => Id;
}

public sealed class KrptSaHoldClassifyComplianceHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.HOLD.CLASSIFY_COMPLIANCE";
    public override string TriggerId => Id;
}

public sealed class KrptSaChannelRefreshInternalHandler(KrptTriggerRegistry registry, IKrptSaAuditSink sink)
    : KrptSaHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SA.CHANNEL.REFRESH_INTERNAL";
    public override string TriggerId => Id;
}
