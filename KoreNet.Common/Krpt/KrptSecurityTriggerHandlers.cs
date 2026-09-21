namespace KoreNet.Common.Krpt;

// One concrete handler per canonical SECURITY trigger, EXCEPT KRPT.SECURITY.DUPLICATE_EVENT,
// which already has a purpose-built handler in KrptDuplicateEventHandler.cs that compares real
// supplied event digests. A second handler for that id would be a duplicate canonical identity.
//
// The names describe what is recorded, not what is done. KrptSecurityIsolateHandler records that
// an isolation was REQUESTED; it does not isolate anything.

public sealed class KrptSecurityAuthFailureHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.AUTH_FAILURE";
    public override string TriggerId => Id;
}

public sealed class KrptSecurityAuthzFailureHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.AUTHZ_FAILURE";
    public override string TriggerId => Id;
}

/// <summary>Records that a key rotation was reported. Rotates no key and revokes no key.</summary>
public sealed class KrptSecurityKeyRotationHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.KEY_ROTATION";
    public override string TriggerId => Id;
}

/// <summary>Records that a credential was REPORTED compromised. Revokes nothing.</summary>
public sealed class KrptSecurityCredentialCompromisedHandler(
    KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.CREDENTIAL_COMPROMISED";
    public override string TriggerId => Id;
}

/// <summary>
/// Records that a signature failure was reported. Performs no verification of its own, so it
/// never states that a signature is valid or invalid - only that a failure was reported.
/// </summary>
public sealed class KrptSecuritySignatureFailureHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.SIGNATURE_FAILURE";
    public override string TriggerId => Id;
}

public sealed class KrptSecurityReplayDetectedHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.REPLAY_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptSecurityTamperDetectedHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.TAMPER_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptSecurityAnomalyHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.ANOMALY";
    public override string TriggerId => Id;
}

/// <summary>Records that an intrusion was reported. Does not contain, block or evict anything.</summary>
public sealed class KrptSecurityIntrusionHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.INTRUSION";
    public override string TriggerId => Id;
}

/// <summary>
/// Records that an isolation was requested. The catalog declares EMERGENCY_STOP; this handler
/// accepts Validate only, so nothing is quarantined, severed or shut down.
/// </summary>
public sealed class KrptSecurityIsolateHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.ISOLATE";
    public override string TriggerId => Id;
}

/// <summary>Records that a recovery was requested. Restores nothing and re-admits nothing.</summary>
public sealed class KrptSecurityRecoverHandler(KrptTriggerRegistry registry, IKrptSecurityAuditSink sink)
    : KrptSecurityHandlerBase(registry, sink)
{
    public const string Id = "KRPT.SECURITY.RECOVER";
    public override string TriggerId => Id;
}
