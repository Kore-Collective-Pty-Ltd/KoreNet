namespace KoreNet.Common.Krpt;

// One concrete handler per canonical LIBRARY-domain trigger. Behaviour lives in the base; these
// exist so each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptLibraryItemChangedHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.ITEM_CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptLibraryImpactAssessmentHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.IMPACT_ASSESSMENT";
    public override string TriggerId => Id;
}

public sealed class KrptLibraryReconcileHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.RECONCILE";
    public override string TriggerId => Id;
}

public sealed class KrptLibraryDeprecateHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.DEPRECATE";
    public override string TriggerId => Id;
}

public sealed class KrptLibraryArchiveHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.ARCHIVE";
    public override string TriggerId => Id;
}

// HIGH + MAKER_CHECKER + APPROVAL_REQUIRED: the dispatcher refuses it without a signed gate;
// the handler still only records the validated request.
public sealed class KrptLibraryEmergencyOverrideHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LIBRARY.EMERGENCY_OVERRIDE";
    public override string TriggerId => Id;
}

public sealed class KrptTrainingGapDetectedHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TRAINING.GAP_DETECTED";
    public override string TriggerId => Id;
}

public sealed class KrptTrainingExpiringHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TRAINING.EXPIRING";
    public override string TriggerId => Id;
}

public sealed class KrptAgentPermissionDriftHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AGENT.PERMISSION_DRIFT";
    public override string TriggerId => Id;
}

public sealed class KrptAgentRecertificationRequiredHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.AGENT.RECERTIFICATION_REQUIRED";
    public override string TriggerId => Id;
}

public sealed class KrptTriggerOrphanedHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.TRIGGER.ORPHANED";
    public override string TriggerId => Id;
}

public sealed class KrptFunctionOrphanedHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.FUNCTION.ORPHANED";
    public override string TriggerId => Id;
}

public sealed class KrptLogicAppUnmonitoredHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.LOGICAPP.UNMONITORED";
    public override string TriggerId => Id;
}

public sealed class KrptContractChangedHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CONTRACT.CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptContractAuditRequiredHandler(KrptTriggerRegistry registry, IKrptLibraryAuditSink sink)
    : KrptLibraryHandlerBase(registry, sink)
{
    public const string Id = "KRPT.CONTRACT.AUDIT_REQUIRED";
    public override string TriggerId => Id;
}
