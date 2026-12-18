namespace KoreNet.Common.Krpt;

// One concrete handler per canonical BLOCK07 trigger. Behaviour lives in the base; these exist
// so each canonical identity is declared and discoverable in the compiled-handler inventory.
//
// The trigger names are the register lifecycle the catalog declares. Naming a handler
// SEAL_RECORD does not mean it seals anything - it records that a seal was reported elsewhere.

public sealed class KrptBlock07CreateRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.CREATE_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptBlock07ValidateRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.VALIDATE_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptBlock07ApproveRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.APPROVE_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptBlock07CommitRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.COMMIT_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptBlock07SealRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.SEAL_RECORD";
    public override string TriggerId => Id;
}

public sealed class KrptBlock07VerifyRecordHandler(KrptTriggerRegistry registry, IKrptBlock07AuditSink sink)
    : KrptBlock07HandlerBase(registry, sink)
{
    public const string Id = "KRPT.BLOCK07.VERIFY_RECORD";
    public override string TriggerId => Id;
}
