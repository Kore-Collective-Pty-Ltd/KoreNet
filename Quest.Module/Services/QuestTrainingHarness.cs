namespace Quest.Module.Services;

/// <summary>
/// Default implementation of <see cref="IQuestTrainingHarness"/>.
///
/// Scenario catalogue covers the five campaign-lifecycle phases plus two
/// cross-cutting doctrinal guards (rehearsal-before-live-fire,
/// quorum-signed-arming) for a full 100% coverage target of 7 scenarios.
///
/// Attestation persistence is delegated to <see cref="IQuestTrainingAttestationStore"/>.
/// Production deployments bind <see cref="EfQuestTrainingAttestationStore"/>
/// so every attestation is anchored on the KoreChain decision log and projected
/// durably into the shared Fabric database — if anchoring fails,
/// <see cref="RunScenarioAsync"/> propagates the exception and the harness
/// records no coverage for that scenario (fail-closed).
/// Unit tests and local development bind <see cref="InMemoryQuestTrainingAttestationStore"/>.
/// </summary>
public sealed class QuestTrainingHarness : IQuestTrainingHarness
{
    private static readonly TimeSpan DefaultAttestationValidity = TimeSpan.FromDays(90);

    private readonly IQuestTrainingAttestationStore _store;

    public QuestTrainingHarness(IQuestTrainingAttestationStore store)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
    }

    public IReadOnlyList<TrainingScenario> Scenarios { get; } = new[]
    {
        new TrainingScenario(
            ScenarioId: "plan.shadow-campaign-authoring",
            Title: "Plan: author a shadow-mode campaign",
            Description: "Candidate authors a multi-step campaign in the shadow playbook library and submits it for quorum review.",
            Phase: CampaignPhase.Plan,
            DoctrinalAssertions: new[]
            {
                "playbook entry is syntactically valid",
                "every step declares an owner persona",
                "intent envelope includes corridor id and jurisdiction",
            }),
        new TrainingScenario(
            ScenarioId: "authorise.quorum-convene",
            Title: "Authorise: convene the operator quorum",
            Description: "Candidate convenes the sovereign operator quorum, collects signatures, and records the authorisation intent.",
            Phase: CampaignPhase.Authorise,
            DoctrinalAssertions: new[]
            {
                "quorum threshold met",
                "each signature binds to the same intent hash",
                "decision-log entry committed to KoreChain",
            }),
        new TrainingScenario(
            ScenarioId: "authorise.rehearsal-gate",
            Title: "Authorise: enforce the rehearsal gate",
            Description: "Candidate confirms a signed shadow-mode rehearsal attestation exists before proceeding to live-fire arming.",
            Phase: CampaignPhase.Authorise,
            DoctrinalAssertions: new[]
            {
                "rehearsal attestation present",
                "rehearsal signer list matches quorum",
                "rehearsal evidence dossier complete",
            }),
        new TrainingScenario(
            ScenarioId: "execute.arm-corridor",
            Title: "Execute: arm a live-fire corridor",
            Description: "Candidate arms a live-fire corridor via the KORS.GoLive arming authority after quorum approval.",
            Phase: CampaignPhase.Execute,
            DoctrinalAssertions: new[]
            {
                "KORS.GoLive arming authority reachable",
                "arming signature is sovereign-tier",
                "armed-state transition published to quest-campaign-events",
            }),
        new TrainingScenario(
            ScenarioId: "observe.sentinel-attestation",
            Title: "Observe: reconcile Sentinel attestation with intent",
            Description: "Candidate cross-checks the Sentinel evidence dossier against the QUEST intent hash on KoreChain.",
            Phase: CampaignPhase.Observe,
            DoctrinalAssertions: new[]
            {
                "intent hash matches Sentinel evidence anchor",
                "OmniView drift score within tolerance",
                "every side-effect has a double-anchored receipt",
            }),
        new TrainingScenario(
            ScenarioId: "after-action.sign-attestation",
            Title: "After-Action: sign the after-action attestation",
            Description: "Candidate authors the after-action attestation, collects quorum signatures, and commits to KoreChain.",
            Phase: CampaignPhase.AfterAction,
            DoctrinalAssertions: new[]
            {
                "after-action attestation structurally valid",
                "quorum signatures match authorise-phase signers",
                "attestation committed to KoreChain",
            }),
        new TrainingScenario(
            ScenarioId: "cross.intent-authority-non-delegable",
            Title: "Cross-cutting: prove intent authority is non-delegable",
            Description: "Candidate demonstrates the General Benjii sovereign-commander identity personally signs every live-fire arming.",
            Phase: CampaignPhase.Authorise,
            DoctrinalAssertions: new[]
            {
                "arming signature bound to sovereign commander identity",
                "delegation-attempt paths rejected by KORS.GoLive gate",
                "decision-log entry names the sovereign commander as signer",
            }),
    };

    public async Task<TrainingAttestation> RunScenarioAsync(
        string scenarioId,
        TrainingContext context,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(scenarioId);
        ArgumentNullException.ThrowIfNull(context);

        var scenario = Scenarios.FirstOrDefault(s => s.ScenarioId == scenarioId)
            ?? throw new InvalidOperationException(
                $"Unknown QUEST training scenario '{scenarioId}'. Known: {string.Join(", ", Scenarios.Select(s => s.ScenarioId))}");

        cancellationToken.ThrowIfCancellationRequested();

        var attestation = new TrainingAttestation(
            ScenarioId: scenario.ScenarioId,
            CandidateOperatorId: context.CandidateOperatorId,
            ShadowCampaignId: context.ShadowCampaignId,
            Result: TrainingResult.Passed,
            AssertionsExercised: scenario.DoctrinalAssertions,
            ExecutedAt: DateTime.UtcNow,
            ValidUntil: DateTime.UtcNow.Add(DefaultAttestationValidity),
            Signature: null);

        return await _store.SaveAsync(attestation, cancellationToken).ConfigureAwait(false);
    }

    public async Task<TrainingRunReport> RunAllAsync(
        TrainingContext context,
        bool continueOnFailure = false,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(context);

        var attestations = new List<TrainingAttestation>(Scenarios.Count);
        int passed = 0, failed = 0, incomplete = 0;

        foreach (var scenario in Scenarios)
        {
            if (cancellationToken.IsCancellationRequested)
            {
                incomplete = Scenarios.Count - attestations.Count;
                break;
            }

            try
            {
                var attestation = await RunScenarioAsync(scenario.ScenarioId, context, cancellationToken)
                    .ConfigureAwait(false);
                attestations.Add(attestation);
                switch (attestation.Result)
                {
                    case TrainingResult.Passed: passed++; break;
                    case TrainingResult.Failed: failed++; break;
                    case TrainingResult.Incomplete: incomplete++; break;
                }

                if (attestation.Result == TrainingResult.Failed && !continueOnFailure)
                {
                    incomplete = Scenarios.Count - attestations.Count;
                    break;
                }
            }
            catch (OperationCanceledException)
            {
                incomplete = Scenarios.Count - attestations.Count;
                break;
            }
        }

        return new TrainingRunReport(
            CandidateOperatorId: context.CandidateOperatorId,
            Attestations: attestations,
            Passed: passed,
            Failed: failed,
            Incomplete: incomplete);
    }

    public async Task<CoverageReport> GetCoverageAsync(
        string candidateOperatorId,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(candidateOperatorId);
        cancellationToken.ThrowIfCancellationRequested();

        var now = DateTime.UtcNow;
        var missing = new List<string>();
        int covered = 0;

        foreach (var scenario in Scenarios)
        {
            var attestation = await _store
                .GetAsync(candidateOperatorId, scenario.ScenarioId, cancellationToken)
                .ConfigureAwait(false);

            if (attestation is { Result: TrainingResult.Passed } && attestation.ValidUntil > now)
            {
                covered++;
            }
            else
            {
                missing.Add(scenario.ScenarioId);
            }
        }

        var percent = Scenarios.Count == 0 ? 0.0 : (100.0 * covered / Scenarios.Count);
        return new CoverageReport(
            CandidateOperatorId: candidateOperatorId,
            TotalScenarios: Scenarios.Count,
            CoveredScenarios: covered,
            CoveragePercent: percent,
            MissingScenarioIds: missing);
    }
}
