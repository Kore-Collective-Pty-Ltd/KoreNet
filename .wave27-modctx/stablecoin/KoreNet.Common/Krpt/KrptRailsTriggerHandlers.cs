namespace KoreNet.Common.Krpt;

// One concrete handler per canonical RAILS trigger. Behaviour lives in the base; these exist so
// each canonical identity is declared and discoverable in the compiled-handler inventory.

public sealed class KrptRailsRegisterHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.REGISTER";
    public override string TriggerId => Id;
}

public sealed class KrptRailsConnectHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.CONNECT";
    public override string TriggerId => Id;
}

public sealed class KrptRailsDisconnectHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.DISCONNECT";
    public override string TriggerId => Id;
}

public sealed class KrptRailsMessageReceivedHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.MESSAGE_RECEIVED";
    public override string TriggerId => Id;
}

public sealed class KrptRailsMessageValidatedHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.MESSAGE_VALIDATED";
    public override string TriggerId => Id;
}

public sealed class KrptRailsMessageRejectedHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.MESSAGE_REJECTED";
    public override string TriggerId => Id;
}

public sealed class KrptRailsStatusChangedHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.STATUS_CHANGED";
    public override string TriggerId => Id;
}

public sealed class KrptRailsReconcileHandler(KrptTriggerRegistry registry, IKrptRailsAuditSink sink)
    : KrptRailsHandlerBase(registry, sink)
{
    public const string Id = "KRPT.RAILS.RECONCILE";
    public override string TriggerId => Id;
}
