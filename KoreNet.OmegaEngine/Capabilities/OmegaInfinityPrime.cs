namespace KoreNet.OmegaEngine.Capabilities;

/// <summary>
/// Evaluates capability lifecycle transitions using OmegaInfinity stage ordering
/// and OmegaPrime approval and assurance rules. A positive result is a preflight
/// finding. The caller must resolve evidence and authority through the existing
/// workflow before any state change or certification.
/// </summary>
public sealed class OmegaInfinityPrimeService(
    OmegaInfinityService infinity,
    OmegaPrimeService prime) : IOmegaCapabilityService
{
    public OmegaCapabilityDescriptor Descriptor { get; } = new(
        "OMEGA-A17", "OmegaInfinityPrime",
        "Approval- and evidence-gated advancement of the capability lifecycle",
        ["OMEGA-04", "OMEGA-A16"], new Dictionary<string, string>
        {
            ["infinity-prime.v1"] = "lifecycle-preflight",
        });

    public sealed record TransitionRequest(
        string From,
        string To,
        string RequestingIdentity,
        IReadOnlyList<string> HeldPermissions,
        string? ApprovalRef,
        string? EvidenceDigest,
        string? AssurerIdentity = null);

    public sealed record TransitionAssessment(bool Eligible, IReadOnlyList<string> Findings);

    public TransitionAssessment AssessTransition(TransitionRequest request)
    {
        var findings = new List<string>();
        if (!infinity.CanAdvance(request.From, request.To))
            findings.Add("transition must advance to the next lifecycle stage");

        if (string.IsNullOrWhiteSpace(request.RequestingIdentity))
            findings.Add("requesting identity is required");
        if (request.EvidenceDigest is not { Length: 64 } digest || !digest.All(Uri.IsHexDigit))
            findings.Add("a SHA-256 evidence digest is required");

        var mode = new OmegaPrimeService.ModeRequest(
            OmegaPrimeService.Mode.Orchestrate, "advance_capability_lifecycle",
            request.RequestingIdentity?.Trim() ?? "", request.HeldPermissions,
            request.ApprovalRef?.Trim(), request.AssurerIdentity?.Trim());
        var orchestration = prime.Authorize(mode);
        findings.AddRange(orchestration.Reasons);

        if (request.To is "verified" or "certified")
        {
            var assurance = prime.Authorize(mode with { Mode = OmegaPrimeService.Mode.Assure });
            findings.AddRange(assurance.Reasons);
        }

        return new TransitionAssessment(findings.Count == 0, findings);
    }

    public Task<OmegaCapabilityProbe> ProbeAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        var evidence = OmegaProbeDigest.Of(["infinity-prime lifecycle preflight"]);
        var request = new TransitionRequest(
            "verified", "certified", "probe-operator", ["orchestrate"],
            "probe-approval", evidence, "probe-assurer");

        var eligible = AssessTransition(request).Eligible;
        var skipRejected = !AssessTransition(request with { From = "implemented" }).Eligible;
        var approvalRequired = !AssessTransition(request with { ApprovalRef = null }).Eligible;
        var evidenceRequired = !AssessTransition(request with { EvidenceDigest = null }).Eligible;
        var independentAssurerRequired = !AssessTransition(request with { AssurerIdentity = "PROBE-OPERATOR" }).Eligible;
        var operational = eligible && skipRejected && approvalRequired && evidenceRequired && independentAssurerRequired;
        var metrics = new Dictionary<string, string>
        {
            ["eligible_transition"] = eligible.ToString(),
            ["skip_rejected"] = skipRejected.ToString(),
            ["approval_required"] = approvalRequired.ToString(),
            ["evidence_required"] = evidenceRequired.ToString(),
            ["independent_assurer_required"] = independentAssurerRequired.ToString(),
        };

        return Task.FromResult(new OmegaCapabilityProbe(
            Descriptor.CapabilityId, operational, metrics,
            operational ? [] : ["self-verification failed: lifecycle preflight returned an incorrect result"],
            OmegaProbeDigest.Of(metrics.Select(pair => $"{pair.Key}={pair.Value}").ToArray())));
    }
}
