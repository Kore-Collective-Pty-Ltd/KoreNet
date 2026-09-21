namespace KoreNet.Common.Krpt;

/// <summary>
/// The four remaining OBSERVABILITY triggers. Each is a thin identity over
/// <see cref="KrptTelemetryHandlerBase"/>; the shared base carries the behaviour so that no
/// single trigger can quietly acquire its own semantics.
///
/// METRIC, SLO_BREACH, LATENCY_BREACH and ERROR_RATE are deliberately absent - each has its own
/// evidence-bound handler that carries a measurement supplied by a named source. These four
/// arrive with nothing measured, so they record the observation and assert no figure.
/// </summary>
public sealed class KrptObservabilityLogHandler(
    KrptTriggerRegistry registry, IKrptTelemetryAuditSink auditSink)
    : KrptTelemetryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.OBSERVABILITY.LOG";

    public override string TriggerId => Id;
}

public sealed class KrptObservabilityTraceHandler(
    KrptTriggerRegistry registry, IKrptTelemetryAuditSink auditSink)
    : KrptTelemetryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.OBSERVABILITY.TRACE";

    public override string TriggerId => Id;
}

public sealed class KrptObservabilityAlertHandler(
    KrptTriggerRegistry registry, IKrptTelemetryAuditSink auditSink)
    : KrptTelemetryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.OBSERVABILITY.ALERT";

    public override string TriggerId => Id;
}

public sealed class KrptObservabilityRecoveryHandler(
    KrptTriggerRegistry registry, IKrptTelemetryAuditSink auditSink)
    : KrptTelemetryHandlerBase(registry, auditSink)
{
    public const string Id = "KRPT.OBSERVABILITY.RECOVERY";

    public override string TriggerId => Id;
}
