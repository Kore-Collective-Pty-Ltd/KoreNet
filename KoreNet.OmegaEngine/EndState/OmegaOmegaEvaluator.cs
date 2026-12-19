namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §3 OMEGAOMEGA — master end-state evaluation and convergence management.
///
/// The evaluator climbs the end-state ladder only as far as the presented
/// evidence supports. It never upgrades an unevidenced criterion, never lets
/// an incomplete capability appear final, and never declares convergence while
/// mandatory criteria remain unsatisfied.
///
/// Verification posture binds the top of the ladder: asserted-but-unverified
/// evidence can never reach Certified (§29 "no certification without
/// verifiable evidence"), and Rejected evidence is discredited — it earns no
/// credit at all, forcing remediation rather than quietly believing the claim.
/// MQSGA satisfaction additionally requires a sealed audit reference: a flag
/// is an assertion, an audit id is evidence.
/// </summary>
public sealed class OmegaOmegaEvaluator
{
    /// <summary>
    /// §3/§29 ladder stages and the acceptance criteria each requires. Checks
    /// receive the whole evidence record so stages can bind to evidence
    /// references (audit ids), not only flags.
    /// </summary>
    private static readonly (OmegaEndState Stage, (string Criterion, Func<OmegaEndStateEvidence, bool> Met)[] Checks)[] Ladder =
    [
        (OmegaEndState.Integrated, [
            ("dependencies_satisfied", e => e.Acceptance.DependenciesSatisfied),
            ("apis_functional", e => e.Acceptance.ApisFunctional),
            ("events_propagate", e => e.Acceptance.EventsPropagate),
            ("workflows_execute", e => e.Acceptance.WorkflowsExecute),
            ("permissions_enforced", e => e.Acceptance.PermissionsEnforced),
        ]),
        (OmegaEndState.Deployed, [
            ("deployment_confirmed", e => e.Acceptance.DeploymentConfirmed),
        ]),
        (OmegaEndState.Operational, [
            ("monitoring_operational", e => e.Acceptance.MonitoringOperational),
            ("human_administration_works", e => e.Acceptance.HumanAdministrationWorks),
        ]),
        (OmegaEndState.Verified, [
            ("audit_evidence_present", e => e.Acceptance.AuditEvidencePresent),
            ("recovery_verified", e => e.Acceptance.RecoveryVerified),
        ]),
        (OmegaEndState.Certified, [
            ("mqsga_requirements_satisfied", e => e.Acceptance.MqsgaRequirementsSatisfied),
            ("mqsga_audit_reference", e =>
                !e.Acceptance.MqsgaRequirementsSatisfied
                || !string.IsNullOrWhiteSpace(e.MqsgaAuditId)),
        ]),
    ];

    /// <summary>
    /// Evaluates one catalogue entry against presented evidence.
    /// Classification order is deliberate: a live failure dominates everything,
    /// a compliance finding dominates operational state, an external block
    /// dominates the ladder once internal implementation exists, an
    /// unverified assertion caps at Verified, and below that the honest
    /// internal state stands on its own.
    /// </summary>
    public OmegaEndStateReport Evaluate(OmegaCatalogueEntry entry, OmegaEndStateEvidence? evidence)
    {
        if (evidence is null or { Assessed: false })
        {
            return new OmegaEndStateReport(
                entry.CatalogueId, entry.Name, entry.Tier,
                OmegaEndState.Discovered, OmegaEndState.Discovered,
                [], [], [], [],
                evidence?.Verification ?? OmegaEvidenceVerification.Asserted);
        }

        // Discredited assertions earn no credit — the entry needs its evidence
        // remediated, not its claims silently believed.
        if (evidence.Verification == OmegaEvidenceVerification.Rejected)
        {
            return new OmegaEndStateReport(
                entry.CatalogueId, entry.Name, entry.Tier,
                OmegaEndState.RemediationRequired, OmegaEndState.Incomplete,
                ["evidence_rejected" + (string.IsNullOrWhiteSpace(evidence.VerificationReason)
                    ? "" : $":{evidence.VerificationReason}")],
                evidence.ExternalBlockers, evidence.ComplianceFindings, evidence.FailureFindings,
                OmegaEvidenceVerification.Rejected);
        }

        var attainment = AttainLadder(evidence, out var unmet);
        // Catalogue requirements without a registered implementation cannot climb the ladder.
        if (entry.ImplementedBy is null && attainment >= OmegaEndState.Implemented)
        {
            attainment = OmegaEndState.RemediationRequired;
            unmet = ["registered_implementation_missing"];
        }
        var verified = evidence.Verification == OmegaEvidenceVerification.Verified;

        OmegaEndState state;
        if (evidence.FailureFindings.Count > 0)
            state = OmegaEndState.Failed;
        else if (evidence.ComplianceFindings.Count > 0)
            state = OmegaEndState.Noncompliant;
        else if (evidence.ExternalBlockers.Count > 0 && attainment >= OmegaEndState.Implemented)
            state = OmegaEndState.ExternalDependencyBlocked;
        else if (attainment == OmegaEndState.Certified && !verified)
        {
            // The ladder is fully claimed but the assertions are unverified —
            // certification is impossible on assertion alone.
            state = OmegaEndState.Verified;
            unmet.Add("evidence_unverified");
        }
        else
            state = attainment;

        return new OmegaEndStateReport(
            entry.CatalogueId, entry.Name, entry.Tier,
            state, attainment, unmet,
            evidence.ExternalBlockers, evidence.ComplianceFindings, evidence.FailureFindings,
            evidence.Verification);
    }

    /// <summary>
    /// §3 convergence: evaluates every catalogue entry against the evidence
    /// supplied by CatalogueId. Entries with no evidence are Discovered —
    /// absence of measurement is a state, not a pass. Convergence requires
    /// every registered entry to reach Certified; anything less is reported
    /// with its open blockers and failures, never claimed.
    /// </summary>
    public OmegaConvergenceReport EvaluateAll(
        IEnumerable<OmegaCatalogueEntry> catalogue,
        IReadOnlyDictionary<string, OmegaEndStateEvidence> evidenceById)
    {
        var entries = catalogue
            .OrderBy(e => e.CatalogueId, StringComparer.Ordinal)
            .Select(e => Evaluate(e, evidenceById.TryGetValue(e.CatalogueId, out var ev) ? ev : null))
            .ToList();

        return new OmegaConvergenceReport(
            entries,
            Converged: entries.Count > 0 && entries.All(r => r.State == OmegaEndState.Certified),
            CertifiedCount: entries.Count(r => r.State == OmegaEndState.Certified),
            TotalCount: entries.Count,
            OpenBlockers: entries.SelectMany(r => r.ExternalBlockers).Distinct(StringComparer.Ordinal).ToList(),
            OpenFailures: entries.SelectMany(r => r.FailureFindings).Distinct(StringComparer.Ordinal).ToList());
    }

    /// <summary>
    /// The highest ladder stage the internal evidence supports. Implementation
    /// status gates the base: nothing reaches Implemented on partial work, and
    /// nothing climbs at all with no implementation.
    /// </summary>
    private static OmegaEndState AttainLadder(OmegaEndStateEvidence evidence, out List<string> unmet)
    {
        if (evidence.Implementation == OmegaImplementationStatus.None)
        {
            unmet = ["implementation"];
            return OmegaEndState.Incomplete;
        }

        if (evidence.Implementation == OmegaImplementationStatus.Partial)
        {
            unmet = ["implementation_complete"];
            return OmegaEndState.RemediationRequired;
        }

        if (!evidence.Acceptance.FunctionalityImplemented)
        {
            unmet = ["functionality_implemented"];
            return OmegaEndState.RemediationRequired;
        }

        var attained = OmegaEndState.Implemented;
        unmet = [];
        foreach (var (stage, checks) in Ladder)
        {
            var missing = checks.Where(c => !c.Met(evidence)).Select(c => c.Criterion).ToList();
            if (missing.Count > 0)
            {
                unmet = missing;
                break;
            }
            attained = stage;
        }
        return attained;
    }
}
