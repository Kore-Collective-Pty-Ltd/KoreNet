namespace KoreNet.Common.Krpt;

// One concrete handler per canonical PARTICIPANT trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptParticipantProspectHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.PROSPECT";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantVerificationHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.VERIFICATION";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantDueDiligenceHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.DUE_DILIGENCE";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantLegalReviewHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.LEGAL_REVIEW";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantTechnicalReviewHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.TECHNICAL_REVIEW";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantSandboxHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.SANDBOX";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantPilotHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.PILOT";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantLiveHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.LIVE";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantSuspendedHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.SUSPENDED";
    public override string TriggerId => Id;
}

public sealed class KrptParticipantOffboardedHandler(KrptTriggerRegistry registry, IKrptParticipantAuditSink sink)
    : KrptParticipantHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTICIPANT.OFFBOARDED";
    public override string TriggerId => Id;
}
