namespace KoreNet.Common.Krpt;

// One concrete handler per canonical PARTNER trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptPartnerInviteHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.INVITE";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerKycHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.KYC";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerKybHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.KYB";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerLegalHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.LEGAL";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerTechnicalHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.TECHNICAL";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerCertificationHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.CERTIFICATION";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerPilotHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.PILOT";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerActivateHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.ACTIVATE";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerSuspendHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.SUSPEND";
    public override string TriggerId => Id;
}

public sealed class KrptPartnerOffboardHandler(KrptTriggerRegistry registry, IKrptPartnerAuditSink sink)
    : KrptPartnerHandlerBase(registry, sink)
{
    public const string Id = "KRPT.PARTNER.OFFBOARD";
    public override string TriggerId => Id;
}
