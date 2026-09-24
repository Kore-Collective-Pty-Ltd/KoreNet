namespace KoreNet.Common.Krpt;

/// <summary>
/// The six PASSPORT triggers. Each is a thin identity over <see cref="KrptPassportHandlerBase"/>;
/// the shared base carries the behaviour so no single step of an application can quietly acquire
/// its own relationship to the legal authority the catalog says this domain depends on.
///
/// None overrides the accepted mode. All six accept VALIDATE and refuse what they declare.
/// </summary>
public sealed class KrptPassportApplicationHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.APPLICATION";

    public override string TriggerId => Id;
}

/// <summary>
/// CRITICAL, an APPROVAL under LEGAL_AUTHORITY. The base refuses APPROVAL_REQUIRED, so this records
/// that an approval step was reported - never that an application was approved.
/// </summary>
public sealed class KrptPassportApproveHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.APPROVE";

    public override string TriggerId => Id;
}

public sealed class KrptPassportIdentityVerifyHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.IDENTITY_VERIFY";

    public override string TriggerId => Id;
}

/// <summary>
/// A COMMAND under LEGAL_AUTHORITY: the act of a state issuing a travel document. Nothing in this
/// project holds that authority, which is why the base refuses the mode this trigger declares.
/// </summary>
public sealed class KrptPassportIssueHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.ISSUE";

    public override string TriggerId => Id;
}

public sealed class KrptPassportRenewHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.RENEW";

    public override string TriggerId => Id;
}

/// <summary>
/// The counterpart to ISSUE, and the more consequential of the two: revoking a travel document
/// strands its holder. A COMMAND under LEGAL_AUTHORITY, refused for the same reason.
/// </summary>
public sealed class KrptPassportRevokeHandler(
    KrptTriggerRegistry registry, IKrptPassportAuditSink auditSink)
    : KrptPassportHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.PASSPORT.REVOKE";

    public override string TriggerId => Id;
}
