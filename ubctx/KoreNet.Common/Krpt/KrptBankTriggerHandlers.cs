namespace KoreNet.Common.Krpt;

// One concrete handler per canonical BANK trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptBankDiscoveredHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.DISCOVERED";
    public override string TriggerId => Id;
}

public sealed class KrptBankContactedHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.CONTACTED";
    public override string TriggerId => Id;
}

public sealed class KrptBankDueDiligenceHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.DUE_DILIGENCE";
    public override string TriggerId => Id;
}

public sealed class KrptBankTechnicalOnboardingHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.TECHNICAL_ONBOARDING";
    public override string TriggerId => Id;
}

public sealed class KrptBankLegalOnboardingHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.LEGAL_ONBOARDING";
    public override string TriggerId => Id;
}

public sealed class KrptBankSandboxHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.SANDBOX";
    public override string TriggerId => Id;
}

public sealed class KrptBankPilotHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.PILOT";
    public override string TriggerId => Id;
}

/// <summary>
/// The domain invariant names this transition explicitly: only independently verified onboarding
/// evidence permits LIVE, and a database record alone is never sufficient. This handler verifies
/// no evidence, so it records only that a transition was reported.
/// </summary>
public sealed class KrptBankLiveHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.LIVE";
    public override string TriggerId => Id;
}

public sealed class KrptBankSuspendedHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.SUSPENDED";
    public override string TriggerId => Id;
}

public sealed class KrptBankOffboardedHandler(KrptTriggerRegistry registry, IKrptBankAuditSink sink)
    : KrptBankHandlerBase(registry, sink)
{
    public const string Id = "KRPT.BANK.OFFBOARDED";
    public override string TriggerId => Id;
}
