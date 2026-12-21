namespace KoreNet.Common.Krpt;

// One concrete handler per canonical GOV trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptGovProposalHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.PROPOSAL";
    public override string TriggerId => Id;
}

public sealed class KrptGovVoteHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.VOTE";
    public override string TriggerId => Id;
}

public sealed class KrptGovApproveHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.APPROVE";
    public override string TriggerId => Id;
}

public sealed class KrptGovRejectHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.REJECT";
    public override string TriggerId => Id;
}

public sealed class KrptGovDelegateHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.DELEGATE";
    public override string TriggerId => Id;
}

public sealed class KrptGovRevokeHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.REVOKE";
    public override string TriggerId => Id;
}

public sealed class KrptGovEmergencyActionHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.EMERGENCY_ACTION";
    public override string TriggerId => Id;
}

public sealed class KrptGovAuditHandler(KrptTriggerRegistry registry, IKrptGovAuditSink sink)
    : KrptGovHandlerBase(registry, sink)
{
    public const string Id = "KRPT.GOV.AUDIT";
    public override string TriggerId => Id;
}
