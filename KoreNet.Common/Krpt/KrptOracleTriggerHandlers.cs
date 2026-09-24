namespace KoreNet.Common.Krpt;

// One concrete handler per canonical ORACLE trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptOracleRegisterHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptOracleAuthenticateHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.AUTHENTICATE";
    public override string TriggerId => Id;
}

public sealed class KrptOracleDataReceivedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.DATA_RECEIVED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleDataValidatedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.DATA_VALIDATED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleDataRejectedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.DATA_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleDeviationDetectedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.DEVIATION_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleQuorumReachedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.QUORUM_REACHED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleQuorumFailedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.QUORUM_FAILED";
    public override string TriggerId => Id;
}

public sealed class KrptOracleStaleHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.STALE";
    public override string TriggerId => Id;
}

public sealed class KrptOracleCompromisedHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.COMPROMISED";
    public override string TriggerId => Id;
}

/// <summary>
/// Records that a suspension was REPORTED. The catalog declares EMERGENCY_STOP for the operation
/// itself; this handler performs no suspension and holds no oracle control plane.
/// </summary>
public sealed class KrptOracleSuspendHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.SUSPEND";
    public override string TriggerId => Id;
}

/// <summary>
/// Records that a restoration was REPORTED. The catalog declares HUMAN_APPROVAL for the operation
/// itself; this handler neither approves nor restores.
/// </summary>
public sealed class KrptOracleRestoreHandler(KrptTriggerRegistry registry, IKrptOracleAuditSink sink)
    : KrptOracleHandlerBase(registry, sink)
{
    public const string Id = "KRPT.ORACLE.RESTORE";
    public override string TriggerId => Id;
}
