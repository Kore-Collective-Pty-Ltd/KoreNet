namespace KoreNet.Common.Krpt;

// One concrete handler per canonical IDENTITY trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptIdentityCreatedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.CREATED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityUpdatedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.UPDATED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentitySuspendedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.SUSPENDED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityRevokedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.REVOKED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityRestoredHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.RESTORED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKycStartedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYC_STARTED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKycCompletedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYC_COMPLETED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKycFailedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYC_FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKybStartedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYB_STARTED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKybCompletedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYB_COMPLETED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityKybFailedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.KYB_FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityCredentialIssuedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.CREDENTIAL_ISSUED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityCredentialVerifiedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.CREDENTIAL_VERIFIED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityCredentialExpiredHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.CREDENTIAL_EXPIRED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityCredentialRevokedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.CREDENTIAL_REVOKED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityWalletBoundHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.WALLET_BOUND";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityWalletUnboundHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.WALLET_UNBOUND";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityDeviceBoundHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.DEVICE_BOUND";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityDeviceRevokedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.DEVICE_REVOKED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityRoleGrantedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.ROLE_GRANTED";
    public override string TriggerId => Id;
}

public sealed class KrptIdentityRoleRevokedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.ROLE_REVOKED";
    public override string TriggerId => Id;
}

// Catalog note: "No automatic authority escalation. Rule 0.16." CRITICAL + MAKER_CHECKER.
public sealed class KrptIdentityAuthorizationChangedHandler(KrptTriggerRegistry registry, IKrptIdentityAuditSink sink)
    : KrptIdentityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.IDENTITY.AUTHORIZATION_CHANGED";
    public override string TriggerId => Id;
}
