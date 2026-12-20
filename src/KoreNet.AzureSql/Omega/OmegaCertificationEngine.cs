using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Derives capability certification status from recorded assessments, gate
/// outcomes, evidence, drift signals and certification decisions.
/// </summary>
/// <remarks>
/// The engine never assigns a status that evidence does not support. There is
/// no input that produces CERTIFIED_PRODUCTION other than every gate passing
/// plus a signed, non-self-issued certification record — that path is the only
/// one that exists, so a completion flag cannot be written around it
/// (directive §5, §6, §17).
///
/// Gate satisfaction is stricter than dimension visibility. Continuous
/// self-probes are deterministic in-process invariant checks: their PASS rows
/// still count in DimensionsPassing and the quality score so probe health is
/// visible, but a PASS machine-identified as self-probe-only is not
/// gate-eligible. Real implementation, functional-test, runtime and audit
/// evidence must come from outside that synthetic loop.
/// </remarks>
public sealed class OmegaCertificationEngine
{
    /// <summary>Inputs an evaluation runs over.</summary>
    public sealed record EvaluationInput(
        OmegaCapability Capability,
        IReadOnlyList<OmegaDimensionAssessment> CurrentAssessments,
        IReadOnlyList<OmegaEvidenceItem> ValidEvidence,
        IReadOnlyList<OmegaDriftSignal> OpenDriftSignals,
        OmegaCertificationRecord? LatestDecision,
        OmegaSeal? LatestDecisionSeal);

    /// <summary>What an evaluation concluded.</summary>
    public sealed record EvaluationResult(
        string DerivedStatus,
        string Reason,
        string? EvidenceRootSha256,
        IReadOnlyList<GateEvaluation> Gates,
        int DimensionsPassing,
        int GatesPassing,
        decimal QualityScore,
        IReadOnlyList<FailedRequirement> FailedRequirements);

    public sealed record GateEvaluation(
        string Gate,
        string Outcome,
        string? EvidenceRootSha256,
        long? CertificationRecordPk,
        string? Detail);

    public sealed record FailedRequirement(
        string DimensionOrGate,
        string Reason,
        string Component);

    /// <summary>Gate ordering — a gate only evaluates once all earlier gates pass.</summary>
    private static readonly IReadOnlyList<string> OrderedGates = OmegaGate.All;

    public EvaluationResult Evaluate(
        EvaluationInput input,
        OmegaScorecard scorecard,
        string actor,
        DateTimeOffset now,
        string correlationId)
    {
        var cap = input.Capability;

        // The evidence root covers every currently-valid evidence item. Anything
        // PASS downstream must commit to this root or to a subset root.
        var evidenceRoot = OmegaEvidenceRoot.Compute(
            input.ValidEvidence.Select(e => e.Sha256));

        // ---- dimension outcomes ------------------------------------------------
        var assessments = input.CurrentAssessments
            .Where(a => OmegaDimension.All.Contains(a.Dimension))
            .GroupBy(a => a.Dimension)
            .ToDictionary(g => g.Key, g => g.OrderByDescending(a => a.EvaluatedAt).First());

        var failedRequirements = new List<FailedRequirement>();
        var dimensionsPassing = 0;
        var anyDimensionFailed = false;
        var gateEligibleDimensions = new HashSet<string>(StringComparer.Ordinal);

        foreach (var dim in OmegaDimension.All)
        {
            if (!assessments.TryGetValue(dim, out var a) || a.Outcome == OmegaOutcome.NotEvaluated)
            {
                failedRequirements.Add(new(dim, "No assessment recorded", dim));
                continue;
            }

            if (a.Outcome == OmegaOutcome.Pass && a.EvidenceRootSha256 is not null)
            {
                dimensionsPassing++;
                if (!OmegaSelfProbe.IsSelfProbeOnlyAssessment(a, input.ValidEvidence))
                {
                    gateEligibleDimensions.Add(dim);
                }
            }
            else
            {
                var failReason = a.Outcome switch
                {
                    OmegaOutcome.Fail => $"Assessment failed: {a.Detail ?? "no detail"}",
                    OmegaOutcome.Blocked => $"Assessment blocked: {a.Detail ?? "external dependency"}",
                    // A PASS without an evidence root cannot happen — the table
                    // constraint rejects it — but if one reaches the engine it is
                    // treated as a failure, not quietly believed.
                    _ => $"Outcome {a.Outcome} without a committed evidence root",
                };
                anyDimensionFailed = true;
                failedRequirements.Add(new(dim, failReason, dim));
            }
        }

        // ---- gate evaluation in order ------------------------------------------
        var gateResults = new List<GateEvaluation>();
        var earlierGateFailed = false;
        OmegaCertificationRecord? certRecord = input.LatestDecision;

        foreach (var gate in OrderedGates)
        {
            GateEvaluation result;
            if (earlierGateFailed)
            {
                result = new(gate, OmegaOutcome.NotEvaluated, null, null,
                    "Earlier gate has not passed");
            }
            else if (gate == OmegaGate.ProductionCertification)
            {
                result = EvaluateCertificationGate(cap, certRecord, input.LatestDecisionSeal, now);
            }
            else
            {
                var required = OmegaGate.RequiredDimensions[gate];
                var missing = required
                    .Where(d => !assessments.TryGetValue(d, out var a)
                                || a.Outcome != OmegaOutcome.Pass
                                || a.EvidenceRootSha256 is null)
                    .ToList();
                var selfProbeOnly = required
                    .Where(d => assessments.TryGetValue(d, out var a)
                                && a.Outcome == OmegaOutcome.Pass
                                && a.EvidenceRootSha256 is not null
                                && !gateEligibleDimensions.Contains(d))
                    .ToList();
                var unsatisfied = missing.Concat(selfProbeOnly).Distinct().ToList();
                var blocked = required
                    .Where(d => assessments.TryGetValue(d, out var a) && a.Outcome == OmegaOutcome.Blocked)
                    .ToList();

                result = unsatisfied.Count == 0
                    ? new(gate, OmegaOutcome.Pass, evidenceRoot, null,
                        $"All {required.Count} required dimensions pass")
                    : blocked.Count > 0
                        ? new(gate, OmegaOutcome.Blocked, null, null,
                            $"Blocked dimensions: {string.Join(",", blocked)}")
                        : new(gate, OmegaOutcome.Fail, null, null,
                            $"Missing or failed dimensions: {string.Join(",", unsatisfied)}"
                            + (selfProbeOnly.Count == 0
                                ? string.Empty
                                : $" (self-probe-only evidence is not gate-eligible: {string.Join(",", selfProbeOnly)})"));
            }

            if (result.Outcome != OmegaOutcome.Pass)
            {
                earlierGateFailed = true;
                if (result.Outcome != OmegaOutcome.NotEvaluated)
                {
                    failedRequirements.Add(new(gate, result.Detail ?? "Gate not satisfied", gate));
                }
            }

            gateResults.Add(result);
        }

        var gatesPassing = gateResults.Count(g => g.Outcome == OmegaOutcome.Pass);
        var anyGateBlocked = gateResults.Any(g => g.Outcome == OmegaOutcome.Blocked);
        var quality = scorecard.Compute(assessments);

        // ---- status derivation ---------------------------------------------------
        var openCriticalDrift = input.OpenDriftSignals
            .Where(d => d.Severity == "CRITICAL" && d.ResolvedAt is null)
            .ToList();
        var openBlockingDrift = input.OpenDriftSignals
            .Where(d => d.ResolvedAt is null && d.Severity is "CRITICAL" or "HIGH")
            .ToList();

        var status = DeriveStatus(cap, gateResults, assessments, dimensionsPassing,
            anyDimensionFailed, anyGateBlocked, openCriticalDrift, openBlockingDrift,
            certRecord);

        var reason = BuildReason(status, gateResults, openCriticalDrift, certRecord);

        return new EvaluationResult(
            status, reason, evidenceRoot, gateResults,
            dimensionsPassing, gatesPassing, quality, failedRequirements);
    }

    private static GateEvaluation EvaluateCertificationGate(
        OmegaCapability cap,
        OmegaCertificationRecord? record,
        OmegaSeal? seal,
        DateTimeOffset now)
    {
        if (record is null || record.Decision != OmegaDecision.Certified)
        {
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, null,
                "No CERTIFIED decision recorded");
        }

        if (string.Equals(record.DecidedBy, record.ImplementedBy, StringComparison.Ordinal))
        {
            // Unreachable through the database — the constraint rejects the row —
            // but the engine fails closed on it too. Certification cannot be
            // self-approved by the implementing agent (directive §17).
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, record.RecordPk,
                "Self-certification rejected: signer equals implementer");
        }

        if (record.SealPk is null || seal is null)
        {
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, record.RecordPk,
                "CERTIFIED decision carries no seal");
        }

        if (record.SealPk != seal.SealPk || seal.CapabilityPk != cap.CapabilityPk)
        {
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, record.RecordPk,
                "Seal does not commit to this capability's decision package");
        }

        if (seal.ExpiresAt is not null && seal.ExpiresAt <= now)
        {
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, record.RecordPk,
                "Seal expired — reassessment required");
        }

        if (record.ReassessmentDue is not null && record.ReassessmentDue <= now)
        {
            return new(OmegaGate.ProductionCertification, OmegaOutcome.Fail, null, record.RecordPk,
                "Reassessment overdue");
        }

        return new(OmegaGate.ProductionCertification, OmegaOutcome.Pass,
            record.EvidenceRootSha256, record.RecordPk,
            $"Certified by {record.DecidedBy}");
    }

    private static string DeriveStatus(
        OmegaCapability cap,
        IReadOnlyList<GateEvaluation> gates,
        IReadOnlyDictionary<string, OmegaDimensionAssessment> assessments,
        int dimensionsPassing,
        bool anyDimensionFailed,
        bool anyGateBlocked,
        IReadOnlyList<OmegaDriftSignal> openCriticalDrift,
        IReadOnlyList<OmegaDriftSignal> openBlockingDrift,
        OmegaCertificationRecord? latestDecision)
    {
        // Terminal decisions stand until superseded by a new record.
        if (latestDecision?.Decision == OmegaDecision.Revoked)
        {
            return OmegaStatus.CertificationRevoked;
        }

        // Critical drift suspends a live certification before anything else is
        // considered (directive §8): certified status cannot outlive its evidence.
        if (openCriticalDrift.Count > 0
            && cap.CurrentStatus is OmegaStatus.CertifiedProduction
                or OmegaStatus.CertificationPending
                or OmegaStatus.ProductionVerified)
        {
            return OmegaStatus.CertificationSuspended;
        }

        var gatesByGate = gates.ToDictionary(g => g.Gate);
        bool Passed(string g) =>
            gatesByGate.TryGetValue(g, out var r) && r.Outcome == OmegaOutcome.Pass;

        if (Passed(OmegaGate.ProductionCertification))
        {
            return OmegaStatus.CertifiedProduction;
        }
        if (Passed(OmegaGate.IndependentAssurance))
        {
            return OmegaStatus.CertificationPending;
        }
        if (Passed(OmegaGate.RuntimeVerification))
        {
            return OmegaStatus.ProductionVerified;
        }
        if (Passed(OmegaGate.ProductionDeployment))
        {
            return OmegaStatus.DeployedUnverified;
        }
        if (Passed(OmegaGate.FunctionalVerification))
        {
            return OmegaStatus.DeploymentPending;
        }
        if (Passed(OmegaGate.Implementation))
        {
            return openBlockingDrift.Count > 0
                ? OmegaStatus.RemediationRequired
                : OmegaStatus.ImplementedUnverified;
        }

        if (anyGateBlocked)
        {
            return OmegaStatus.BlockedExternalDependency;
        }
        if (anyDimensionFailed)
        {
            return OmegaStatus.RemediationRequired;
        }
        if (assessments.Count > 0 || dimensionsPassing > 0)
        {
            return OmegaStatus.PartiallyImplemented;
        }

        // No assessments and no passing dimensions. DISCOVERED means a registered
        // owner and at least one source repository are known; anything less has
        // never been discovered at all.
        return !string.IsNullOrWhiteSpace(cap.SourceRepositories)
            && cap.SourceRepositories != "[]"
                ? OmegaStatus.Discovered
                : OmegaStatus.NotDiscovered;
    }

    private static string BuildReason(
        string status,
        IReadOnlyList<GateEvaluation> gates,
        IReadOnlyList<OmegaDriftSignal> drift,
        OmegaCertificationRecord? decision)
    {
        var passing = gates.Count(g => g.Outcome == OmegaOutcome.Pass);
        return status switch
        {
            OmegaStatus.CertificationSuspended =>
                $"Suspended by {drift.Count} unresolved critical drift signal(s): " +
                string.Join(",", drift.Select(d => d.SignalType)),
            OmegaStatus.CertifiedProduction =>
                $"All 8 gates pass; certified by {decision?.DecidedBy}",
            OmegaStatus.CertificationRevoked =>
                $"Certification revoked by {decision?.DecidedBy}",
            _ =>
                $"{passing}/8 gates passing. First failing gate: " +
                (gates.FirstOrDefault(g => g.Outcome != OmegaOutcome.Pass)?.Gate ?? "none"),
        };
    }
}
