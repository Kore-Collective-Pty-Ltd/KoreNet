namespace KoreNet.Common.Krpt;

/// <summary>
/// The four DIPLOMATIC triggers. Each is a thin identity over
/// <see cref="KrptDiplomaticHandlerBase"/>; the shared base carries the behaviour so no single step
/// of an accreditation can quietly acquire its own relationship to the legal authority this domain
/// depends on.
///
/// None overrides the accepted mode. All four accept VALIDATE - which for CREDENTIAL_VERIFY is also
/// the mode it declares, since verification is read-only - and refuse everything else.
/// </summary>
public sealed class KrptDiplomaticAccreditHandler(
    KrptTriggerRegistry registry, IKrptDiplomaticAuditSink auditSink)
    : KrptDiplomaticHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DIPLOMATIC.ACCREDIT";

    public override string TriggerId => Id;
}

/// <summary>
/// CRITICAL under LEGAL_AUTHORITY, but the one trigger here whose declared mode is VALIDATE:
/// checking a credential is a read, not an act. The base accepts it for that reason.
/// </summary>
public sealed class KrptDiplomaticCredentialVerifyHandler(
    KrptTriggerRegistry registry, IKrptDiplomaticAuditSink auditSink)
    : KrptDiplomaticHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DIPLOMATIC.CREDENTIAL_VERIFY";

    public override string TriggerId => Id;
}

/// <summary>
/// A COMMAND under LEGAL_AUTHORITY: withdrawing diplomatic standing. The base refuses the mode it
/// declares, so this records that a revocation step was reported - never that standing was removed.
/// </summary>
public sealed class KrptDiplomaticRevokeHandler(
    KrptTriggerRegistry registry, IKrptDiplomaticAuditSink auditSink)
    : KrptDiplomaticHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DIPLOMATIC.REVOKE";

    public override string TriggerId => Id;
}

public sealed class KrptDiplomaticStatusRequestHandler(
    KrptTriggerRegistry registry, IKrptDiplomaticAuditSink auditSink)
    : KrptDiplomaticHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.DIPLOMATIC.STATUS_REQUEST";

    public override string TriggerId => Id;
}
