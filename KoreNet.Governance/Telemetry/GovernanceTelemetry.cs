using System.Diagnostics;
using System.Diagnostics.Metrics;

namespace KoreNet.Governance.Telemetry;

/// <summary>
/// OpenTelemetry instrumentation for the governance pipeline.
/// Emits metrics, traces, and structured logs for Application Insights and Prometheus.
/// </summary>
public static class GovernanceTelemetry
{
    public static readonly string ServiceName = "KoreNet.Governance";
    public static readonly string ServiceVersion = "10.7.7";

    /// <summary>ActivitySource for distributed tracing.</summary>
    public static readonly ActivitySource ActivitySource = new(ServiceName, ServiceVersion);

    /// <summary>Meter for governance metrics.</summary>
    private static readonly Meter Meter = new(ServiceName, ServiceVersion);

    // Counters
    public static readonly Counter<long> EvaluationsTotal = Meter.CreateCounter<long>(
        "governance.evaluations.total", "evaluations", "Total governance evaluations performed");

    public static readonly Counter<long> DecisionsAllow = Meter.CreateCounter<long>(
        "governance.decisions.allow", "decisions", "Total Allow decisions");

    public static readonly Counter<long> DecisionsAllowWithConditions = Meter.CreateCounter<long>(
        "governance.decisions.allow_with_conditions", "decisions", "Total AllowWithConditions decisions");

    public static readonly Counter<long> DecisionsHold = Meter.CreateCounter<long>(
        "governance.decisions.hold", "decisions", "Total Hold decisions");

    public static readonly Counter<long> DecisionsReject = Meter.CreateCounter<long>(
        "governance.decisions.reject", "decisions", "Total Reject decisions");

    public static readonly Counter<long> DecisionsEscalate = Meter.CreateCounter<long>(
        "governance.decisions.escalate", "decisions", "Total Escalate decisions");

    public static readonly Counter<long> DecisionsKillSwitch = Meter.CreateCounter<long>(
        "governance.decisions.kill_switch", "decisions", "Total KillSwitch decisions");

    public static readonly Counter<long> LayerFailures = Meter.CreateCounter<long>(
        "governance.layer.failures", "failures", "Total layer evaluation failures");

    public static readonly Counter<long> BypassesDetected = Meter.CreateCounter<long>(
        "governance.bypasses.detected", "bypasses", "Total bypass paths detected");

    public static readonly Counter<long> ReleaseRevalidations = Meter.CreateCounter<long>(
        "governance.release.revalidations", "revalidations", "Total settlement release revalidations");

    public static readonly Counter<long> ReleaseRevalidationFailures = Meter.CreateCounter<long>(
        "governance.release.revalidation_failures", "failures", "Total release revalidation failures");

    public static readonly Counter<long> CorridorPauses = Meter.CreateCounter<long>(
        "governance.interventions.corridor_pauses", "pauses", "Total corridor pause interventions");

    public static readonly Counter<long> VaultFreezes = Meter.CreateCounter<long>(
        "governance.interventions.vault_freezes", "freezes", "Total vault freeze interventions");

    public static readonly Counter<long> SentinelEscalations = Meter.CreateCounter<long>(
        "governance.sentinel.escalations", "escalations", "Total Sentinel escalations");

    // Histograms
    public static readonly Histogram<double> EvaluationDuration = Meter.CreateHistogram<double>(
        "governance.evaluation.duration_ms", "ms", "Governance evaluation duration in milliseconds");

    public static readonly Histogram<double> LayerEvaluationDuration = Meter.CreateHistogram<double>(
        "governance.layer.duration_ms", "ms", "Individual layer evaluation duration in milliseconds");

    public static readonly Histogram<double> ReleaseGateDuration = Meter.CreateHistogram<double>(
        "governance.release_gate.duration_ms", "ms", "Settlement release gate duration in milliseconds");

    /// <summary>Record a governance decision metric.</summary>
    public static void RecordDecision(Enums.GovernanceDecision decision)
    {
        EvaluationsTotal.Add(1);
        switch (decision)
        {
            case Enums.GovernanceDecision.Allow: DecisionsAllow.Add(1); break;
            case Enums.GovernanceDecision.AllowWithConditions: DecisionsAllowWithConditions.Add(1); break;
            case Enums.GovernanceDecision.Hold: DecisionsHold.Add(1); break;
            case Enums.GovernanceDecision.Reject: DecisionsReject.Add(1); break;
            case Enums.GovernanceDecision.Escalate: DecisionsEscalate.Add(1); break;
            case Enums.GovernanceDecision.KillSwitch: DecisionsKillSwitch.Add(1); break;
        }
    }
}
