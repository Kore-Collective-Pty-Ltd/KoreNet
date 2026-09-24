namespace Quest.Module.Services;

/// <summary>
/// Training harness for the Q.U.E.S.T. command-centre doctrine.
///
/// The harness drives a deterministic replay of the canonical campaign
/// lifecycle (Plan → Authorise → Execute → Observe → After-Action) across
/// every scenario in the doctrine catalogue. Each scenario records a
/// training attestation the sovereign operator quorum signs off on
/// before a candidate operator is permitted to arm live-fire corridors.
///
/// The harness is deliberately read-only with respect to live operations:
/// every scenario executes against a shadow campaign context and emits
/// training events on the <c>quest-campaign-events</c> topic for audit.
/// </summary>
public interface IQuestTrainingHarness
{
    /// <summary>
    /// The canonical set of training scenarios packaged with the harness.
    /// Each entry represents one campaign-lifecycle exercise a candidate
    /// operator must complete before sign-off.
    /// </summary>
    IReadOnlyList<TrainingScenario> Scenarios { get; }

    /// <summary>
    /// Run a single scenario end-to-end and return the attestation.
    /// Throws <see cref="InvalidOperationException"/> if the scenario
    /// id is not in <see cref="Scenarios"/>.
    /// </summary>
    Task<TrainingAttestation> RunScenarioAsync(
        string scenarioId,
        TrainingContext context,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Run every scenario in <see cref="Scenarios"/>. The harness stops
    /// at the first failed scenario unless <paramref name="continueOnFailure"/>
    /// is true, in which case it records the failure and continues.
    /// </summary>
    Task<TrainingRunReport> RunAllAsync(
        TrainingContext context,
        bool continueOnFailure = false,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Returns the current 100%-training coverage report for the given
    /// candidate operator. Coverage is defined as: every scenario has a
    /// signed attestation whose validity window is still open.
    /// </summary>
    Task<CoverageReport> GetCoverageAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// A training scenario — one self-contained exercise of the campaign lifecycle.
/// </summary>
public sealed record TrainingScenario(
    string ScenarioId,
    string Title,
    string Description,
    CampaignPhase Phase,
    IReadOnlyList<string> DoctrinalAssertions);

/// <summary>
/// Campaign-lifecycle phases the harness exercises.
/// </summary>
public enum CampaignPhase
{
    Plan,
    Authorise,
    Execute,
    Observe,
    AfterAction,
}

/// <summary>
/// Training execution context. Bundles the candidate operator, the shadow
/// campaign id, and the attesting quorum member to make the harness call-site
/// auditable.
/// </summary>
public sealed record TrainingContext(
    string CandidateOperatorId,
    string ShadowCampaignId,
    string AttestingQuorumMemberId);

/// <summary>
/// Attestation produced when a scenario runs to completion without a
/// doctrinal assertion failing. The <c>Signature</c> field is populated
/// by the LICK signer on production deployments (no-op in harness tests).
/// </summary>
public sealed record TrainingAttestation(
    string ScenarioId,
    string CandidateOperatorId,
    string ShadowCampaignId,
    TrainingResult Result,
    IReadOnlyList<string> AssertionsExercised,
    DateTime ExecutedAt,
    DateTime ValidUntil,
    string? FailureReason = null,
    string? Signature = null);

/// <summary>
/// Training outcomes. <c>Passed</c> means every assertion in the scenario
/// held; <c>Failed</c> means at least one failed and <c>FailureReason</c>
/// carries the first one; <c>Incomplete</c> means the harness itself was
/// interrupted (e.g. cancellation).
/// </summary>
public enum TrainingResult
{
    Passed,
    Failed,
    Incomplete,
}

/// <summary>
/// Aggregated report from <c>RunAllAsync</c>.
/// </summary>
public sealed record TrainingRunReport(
    string CandidateOperatorId,
    IReadOnlyList<TrainingAttestation> Attestations,
    int Passed,
    int Failed,
    int Incomplete);

/// <summary>
/// Coverage report. Candidates reach 100% coverage when every canonical
/// scenario has a <c>Passed</c> attestation with an open validity window.
/// </summary>
public sealed record CoverageReport(
    string CandidateOperatorId,
    int TotalScenarios,
    int CoveredScenarios,
    double CoveragePercent,
    IReadOnlyList<string> MissingScenarioIds);
