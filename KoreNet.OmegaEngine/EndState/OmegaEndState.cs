namespace KoreNet.OmegaEngine.EndState;

/// <summary>
/// §3 end-state classifications. Discovered..Certified form the attainment
/// ladder an evidence record climbs; ExternalDependencyBlocked, Noncompliant
/// and Failed are terminals that override the ladder rather than sit on it.
/// </summary>
public enum OmegaEndState
{
    Discovered = 0,
    Incomplete = 1,
    RemediationRequired = 2,
    Implemented = 3,
    Integrated = 4,
    Deployed = 5,
    Operational = 6,
    Verified = 7,
    Certified = 8,
    ExternalDependencyBlocked = 9,
    Noncompliant = 10,
    Failed = 11,
}

/// <summary>§6 implementation presence — partial work is remediation, not implementation.</summary>
public enum OmegaImplementationStatus { None, Partial, Complete }

/// <summary>
/// Whether the assertions in an evidence record have been independently
/// verified. Asserted is the default for human submissions; probe-measured
/// evidence is Verified by construction; Rejected records are discredited and
/// contribute no credit to the ladder.
/// </summary>
public enum OmegaEvidenceVerification { Asserted, Verified, Rejected }

/// <summary>
/// §3/§29 mandatory acceptance criteria. Every flag must be backed by evidence
/// the reporter can produce on demand; the evaluator never assumes a criterion
/// and never upgrades an unevidenced one.
/// </summary>
public sealed record OmegaAcceptance(
    bool FunctionalityImplemented,
    bool DependenciesSatisfied,
    bool ApisFunctional,
    bool EventsPropagate,
    bool WorkflowsExecute,
    bool PermissionsEnforced,
    bool MonitoringOperational,
    bool AuditEvidencePresent,
    bool RecoveryVerified,
    bool DeploymentConfirmed,
    bool HumanAdministrationWorks,
    bool MqsgaRequirementsSatisfied)
{
    public static readonly OmegaAcceptance None = new(
        false, false, false, false, false, false,
        false, false, false, false, false, false);
}

/// <summary>
/// The evidence an operator or automated verifier presents for one catalogue
/// entry. Findings and blockers are evidence references, not free-text claims.
/// An evidence record with <see cref="Assessed"/> false means the entry has
/// been discovered but never measured — it classifies Discovered, not
/// Incomplete, because nothing about it has been verified yet.
/// </summary>
public sealed record OmegaEndStateEvidence(
    string CatalogueId,
    bool Assessed,
    OmegaImplementationStatus Implementation,
    OmegaAcceptance Acceptance,
    IReadOnlyList<string> ExternalBlockers,
    IReadOnlyList<string> ComplianceFindings,
    IReadOnlyList<string> FailureFindings)
{
    /// <summary>Entry registered in the catalogue but never assessed.</summary>
    public static OmegaEndStateEvidence Unassessed(string catalogueId) => new(
        catalogueId, Assessed: false, OmegaImplementationStatus.None,
        OmegaAcceptance.None, [], [], []);

    /// <summary>
    /// Where this evidence came from — "probe:&lt;capabilityId&gt;:&lt;digest&gt;"
    /// for measured self-verification, "operator:&lt;identity&gt;" for human
    /// submission. Provenance is part of the evidence: a classification is
    /// only as trustworthy as its source, and the record must say which.
    /// </summary>
    public string? Source { get; init; }

    /// <summary>The identity that submitted this evidence, when human-submitted.</summary>
    public string? SubmittedBy { get; init; }

    /// <summary>Verification posture — Asserted until an independent verifier acts.</summary>
    public OmegaEvidenceVerification Verification { get; init; } = OmegaEvidenceVerification.Asserted;

    /// <summary>The independent verifier's identity, when verified or rejected.</summary>
    public string? VerifiedBy { get; init; }

    /// <summary>Approval note or rejection reason supplied by the verifier.</summary>
    public string? VerificationReason { get; init; }

    /// <summary>
    /// Reference to the sealed MQSGA audit report backing
    /// <see cref="OmegaAcceptance.MqsgaRequirementsSatisfied"/>. The criterion
    /// is unmet without it — a flag is an assertion, an audit id is evidence.
    /// </summary>
    public string? MqsgaAuditId { get; init; }
}

/// <summary>
/// The evaluated state of one catalogue entry. <see cref="InternalAttainment"/>
/// records how far the internal evidence climbs the ladder independent of
/// external blockers, so an externally blocked capability still shows its real
/// internal state rather than hiding behind the block.
/// </summary>
public sealed record OmegaEndStateReport(
    string CatalogueId,
    string Name,
    OmegaTier Tier,
    OmegaEndState State,
    OmegaEndState InternalAttainment,
    IReadOnlyList<string> UnmetCriteria,
    IReadOnlyList<string> ExternalBlockers,
    IReadOnlyList<string> ComplianceFindings,
    IReadOnlyList<string> FailureFindings,
    OmegaEvidenceVerification Verification);

/// <summary>
/// §3 convergence verdict across the whole catalogue. <see cref="Converged"/>
/// is true only when every registered entry is Certified — OMEGAOMEGA never
/// declares end-state convergence while any criterion remains unsatisfied.
/// </summary>
public sealed record OmegaConvergenceReport(
    IReadOnlyList<OmegaEndStateReport> Entries,
    bool Converged,
    int CertifiedCount,
    int TotalCount,
    IReadOnlyList<string> OpenBlockers,
    IReadOnlyList<string> OpenFailures);
