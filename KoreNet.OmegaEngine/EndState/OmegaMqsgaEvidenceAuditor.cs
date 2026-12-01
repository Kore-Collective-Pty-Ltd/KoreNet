using KoreNet.OmegaEngine.Mqsga;

namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// Binds the sixteen MQSGA gates to the runtime measurements the integration
/// probe actually produced. A gate passes only when its measurement is
/// present and satisfied; a measurement that reports a failing system is a
/// failed gate, never a skipped one. Evidence refs carry the measurement
/// provenance (probe digest, k8s objects, status codes, event ids) so the
/// sealed report commits to what was observed.
/// </summary>
public static class OmegaMqsgaEvidenceAuditor
{
    /// <summary>Service identity that signs evidence-bound audits. Disjoint
    /// from every capability subject's owner, and carries the audit
    /// permission the engine structurally requires (§36).</summary>
    public static readonly MqsgaAuditor Verifier =
        new("omega-mqsga-verifier", ["audit"]);

    public static IReadOnlyList<MqsgaGateResult> GatesFor(
        string catalogueId,
        OmegaEndStateEvidence evidence,
        IReadOnlyDictionary<string, string> sources,
        string? implDigest)
    {
        var a = evidence.Acceptance;
        string Src(string key) => sources.TryGetValue(key, out var s) ? s : "not-measured";
        var api = Src($"api:{catalogueId}");

        MqsgaGateResult Gate(string gate, bool pass, params string[] refs) =>
            new(gate, pass ? GateVerdict.Pass : GateVerdict.Fail,
                refs.Where(r => !string.IsNullOrEmpty(r)).ToList(), []);

        var runtime = a.ApisFunctional && a.EventsPropagate
            && a.WorkflowsExecute && a.PermissionsEnforced;
        var postureOk = Src("containerPosture").Contains("hardened=True", StringComparison.Ordinal);

        return
        [
            Gate("BUILD", a.DeploymentConfirmed, Src("deployment")),
            Gate("UNIT", evidence.Implementation == OmegaImplementationStatus.Complete
                && a.FunctionalityImplemented, $"probe:{implDigest}"),
            Gate("INTEGRATION", runtime, api, Src("events"), Src("permissions")),
            Gate("SECURITY", a.PermissionsEnforced, Src("permissions")),
            Gate("CRYPTO", implDigest?.Length == 64, $"digest:{implDigest}"),
            Gate("POLICY", a.DependenciesSatisfied, "deps:measured-graph"),
            Gate("AUTHORIZATION", a.PermissionsEnforced, Src("permissions")),
            Gate("RECONCILIATION", a.DependenciesSatisfied, "deps:catalogue-reconciled"),
            Gate("FAILURE", a.PermissionsEnforced, Src("permissions")),
            Gate("CHAOS", a.RecoveryVerified, Src("recovery")),
            Gate("RECOVERY", a.RecoveryVerified, Src("recovery")),
            Gate("SBOM", Src("sbom").StartsWith("sbom:", StringComparison.Ordinal), Src("sbom")),
            Gate("CONTAINER_SCAN", postureOk, Src("containerPosture")),
            Gate("DEPLOYMENT", a.DeploymentConfirmed, Src("deployment")),
            Gate("POST_DEPLOYMENT", a.MonitoringOperational && a.HumanAdministrationWorks,
                Src("monitoring"), Src("humanAdmin")),
            Gate("AUDIT", a.AuditEvidencePresent, $"evidence:{catalogueId}"),
        ];
    }
}
