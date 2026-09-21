namespace KoreNet.Common.Krpt;

// One concrete handler per canonical COMPLIANCE trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
// A handler named BLOCK or RELEASE records that signal; it does not block or release anything.

public sealed class KrptComplianceKycHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.KYC";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceKybHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.KYB";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceAmlHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.AML";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceCftHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.CFT";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceSanctionsHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.SANCTIONS";
    public override string TriggerId => Id;
}

public sealed class KrptCompliancePepHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.PEP";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceTransactionMonitorHandler(
    KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.TRANSACTION_MONITOR";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceRiskReviewHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.RISK_REVIEW";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceEscalationHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.ESCALATION";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceBlockHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.BLOCK";
    public override string TriggerId => Id;
}

public sealed class KrptComplianceReleaseHandler(KrptTriggerRegistry registry, IKrptComplianceAuditSink sink)
    : KrptComplianceHandlerBase(registry, sink)
{
    public const string Id = "KRPT.COMPLIANCE.RELEASE";
    public override string TriggerId => Id;
}
