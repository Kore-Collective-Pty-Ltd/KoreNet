using System.Diagnostics.CodeAnalysis;
using KoreNation.Genesis.Module.Enums;

namespace KoreNation.Genesis.Module.Domain;

/// <summary>
/// Immutable record of a single KoreNation genesis state transition.
///
/// Invariants:
///   - TransitionId is unique, deterministic, and computed from inputs.
///   - PreviousState and NextState must be distinct.
///   - All fields except Signature are set at creation; Signature is set after LICK signing.
///   - Once Sealed = true, no fields may be modified.
///
/// Threat assumptions:
///   - Record may be read by auditors, regulators, and adversarial parties.
///   - Must not contain secrets, PII beyond participant ID, or internal topology.
/// </summary>
public sealed record KoreNationGenesisTransition
{
    /// <summary>
    /// Deterministic transition ID: SHA-256 of (GenesisBlockId|PreviousState|NextState|TransitionAtUtc.Ticks|CorrelationId).
    /// Computed at construction; never mutated.
    /// </summary>
    public required string TransitionId { get; init; }

    /// <summary>KoreChain anchor ID of the genesis block this transition belongs to.</summary>
    public required string GenesisBlockId { get; init; }

    /// <summary>Correlation ID from the request that triggered this transition.</summary>
    public required string CorrelationId { get; init; }

    /// <summary>State before the transition.</summary>
    public required KoreNationGenesisState PreviousState { get; init; }

    /// <summary>State after the transition.</summary>
    public required KoreNationGenesisState NextState { get; init; }

    /// <summary>Categorized reason for the transition.</summary>
    public required GenesisTransitionReason Reason { get; init; }

    /// <summary>Human-readable description of what triggered this transition.</summary>
    public required string Description { get; init; }

    /// <summary>
    /// KoreID of the principal that authorized this transition.
    /// For multi-sig transitions, this is the initiating principal; co-signatories are in CoSignatories.
    /// </summary>
    public required string AuthorizedByKoreId { get; init; }

    /// <summary>
    /// KoreIDs of additional co-signatories required by this transition type.
    /// Empty for single-authority transitions.
    /// </summary>
    public IReadOnlyList<string> CoSignatories { get; init; } = Array.Empty<string>();

    /// <summary>Wall-clock UTC timestamp at the moment of transition. Note: clock may drift. Use CorrelationId for ordering.</summary>
    public required DateTimeOffset TransitionAtUtc { get; init; }

    /// <summary>LICK signature over (TransitionId|PreviousState|NextState|TransitionAtUtc.Ticks). Set after signing.</summary>
    public string? LickSignature { get; init; }

    /// <summary>KoreChain transaction ID once this transition has been anchored.</summary>
    public string? KoreChainTxId { get; init; }

    /// <summary>Whether this transition record has been finalized and anchored. Immutable once true.</summary>
    public bool IsAnchored { get; init; }

    /// <summary>Metadata: operational context, module versions, etc. Must not contain secrets.</summary>
    public IReadOnlyDictionary<string, string> Metadata { get; init; } = new Dictionary<string, string>();

    /// <summary>Creates a sealed version of this transition after KoreChain anchoring.</summary>
    public KoreNationGenesisTransition Seal(string koreChainTxId, string lickSignature) =>
        this with { KoreChainTxId = koreChainTxId, LickSignature = lickSignature, IsAnchored = true };
}

/// <summary>
/// Live state of the KoreNation genesis process.
///
/// Key invariants:
///   - CurrentState advances strictly forward (except SUSPENDED which can return to prior state).
///   - TransitionHistory is append-only; existing entries are never modified.
///   - GenesisBlockId is set at GENESIS_ANCHORED and never changed.
///   - LaunchAuthorizedAtUtc is set exactly once, at the SATOSHI_ARMED → LIVE transition.
/// </summary>
public sealed class KoreNationGenesisContext
{
    /// <summary>Unique context ID — one per KoreNation instance.</summary>
    public string ContextId { get; init; } = $"GEN-CTX-{Guid.NewGuid():N}".ToUpperInvariant();

    /// <summary>Human-readable name for this KoreNation instantiation.</summary>
    public required string NetworkName { get; set; }

    /// <summary>Current genesis state.</summary>
    public KoreNationGenesisState CurrentState { get; private set; } = KoreNationGenesisState.DORMANT;

    /// <summary>State this context was in before an emergency SUSPENDED transition. Null if not suspended.</summary>
    public KoreNationGenesisState? StateBeforeSuspension { get; private set; }

    /// <summary>KoreChain anchor ID of the genesis block. Set at GENESIS_ANCHORED; immutable thereafter.</summary>
    public string? GenesisBlockId { get; private set; }

    /// <summary>Epoch ID from genesis block. Set at GENESIS_ANCHORED; immutable thereafter.</summary>
    public string? GenesisEpochId { get; private set; }

    /// <summary>
    /// Append-only history of all state transitions.
    /// MUST NOT be exposed as mutable outside this class.
    /// </summary>
    private readonly List<KoreNationGenesisTransition> _transitionHistory = new();
    public IReadOnlyList<KoreNationGenesisTransition> TransitionHistory => _transitionHistory.AsReadOnly();

    /// <summary>Timestamp when the context was created (DORMANT entered).</summary>
    public DateTimeOffset CreatedAtUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Timestamp when the LIVE state was entered. Null until then.</summary>
    public DateTimeOffset? LaunchAuthorizedAtUtc { get; private set; }

    /// <summary>Version tag for the genesis context schema.</summary>
    public string SchemaVersion { get; init; } = "7.7.7";

    // ── State machine operations ─────────────────────────────────────────────

    /// <summary>
    /// Applies a validated transition to this context.
    /// Throws if the transition is not valid for the current state.
    /// This is the ONLY mutation path for CurrentState.
    /// </summary>
    /// <exception cref="InvalidOperationException">If transition is not valid.</exception>
    public void ApplyTransition(KoreNationGenesisTransition transition)
    {
        if (transition.PreviousState != CurrentState)
            throw new InvalidOperationException(
                $"Transition mismatch: expected PreviousState={CurrentState} but got {transition.PreviousState}. " +
                $"CorrelationId={transition.CorrelationId}");

        // Record pre-suspension state
        if (transition.NextState == KoreNationGenesisState.SUSPENDED)
            StateBeforeSuspension = CurrentState;
        else if (CurrentState == KoreNationGenesisState.SUSPENDED && transition.NextState != KoreNationGenesisState.HALTED)
            StateBeforeSuspension = null; // Cleared on resume

        // Capture genesis anchoring metadata
        if (transition.NextState == KoreNationGenesisState.GENESIS_ANCHORED)
        {
            if (transition.Metadata.TryGetValue("genesisBlockId", out var gbId))
                GenesisBlockId = gbId;
            if (transition.Metadata.TryGetValue("epochId", out var epId))
                GenesisEpochId = epId;
        }

        // Record launch timestamp
        if (transition.NextState == KoreNationGenesisState.LIVE)
            LaunchAuthorizedAtUtc = transition.TransitionAtUtc;

        CurrentState = transition.NextState;
        _transitionHistory.Add(transition);
    }

    /// <summary>Returns the most recent transition record, or null if no transitions have occurred.</summary>
    public KoreNationGenesisTransition? LatestTransition =>
        _transitionHistory.Count > 0 ? _transitionHistory[^1] : null;

    /// <summary>Whether the network is currently operational and accepting settlement.</summary>
    public bool IsLive => CurrentState == KoreNationGenesisState.LIVE;

    /// <summary>Whether the network is in a halted state and cannot process transactions.</summary>
    public bool IsHalted => CurrentState == KoreNationGenesisState.HALTED;

    // ── Persistence restore ───────────────────────────────────────────────────

    /// <summary>
    /// Restores a <see cref="KoreNationGenesisContext"/> from persisted state.
    /// Does NOT apply transitions — all history must be supplied pre-built.
    /// </summary>
    public static KoreNationGenesisContext Restore(
        string contextId,
        string networkName,
        KoreNationGenesisState currentState,
        KoreNationGenesisState? stateBeforeSuspension,
        string? genesisBlockId,
        string? genesisEpochId,
        DateTimeOffset createdAtUtc,
        DateTimeOffset? launchAuthorizedAtUtc,
        string schemaVersion,
        IEnumerable<KoreNationGenesisTransition> transitionHistory)
    {
        return new KoreNationGenesisContext(
            contextId, networkName, currentState, stateBeforeSuspension,
            genesisBlockId, genesisEpochId, createdAtUtc, launchAuthorizedAtUtc,
            schemaVersion, transitionHistory);
    }

    /// <summary>Public parameterless constructor for object-initializer syntax. Required members must be set by the caller.</summary>
    public KoreNationGenesisContext() { }

    // Private restore constructor — bypasses required init pattern
    [SetsRequiredMembers]
    private KoreNationGenesisContext(
        string contextId,
        string networkName,
        KoreNationGenesisState currentState,
        KoreNationGenesisState? stateBeforeSuspension,
        string? genesisBlockId,
        string? genesisEpochId,
        DateTimeOffset createdAtUtc,
        DateTimeOffset? launchAuthorizedAtUtc,
        string schemaVersion,
        IEnumerable<KoreNationGenesisTransition> transitionHistory)
    {
        ContextId = contextId;
        NetworkName = networkName;
        CurrentState = currentState;
        StateBeforeSuspension = stateBeforeSuspension;
        GenesisBlockId = genesisBlockId;
        GenesisEpochId = genesisEpochId;
        CreatedAtUtc = createdAtUtc;
        LaunchAuthorizedAtUtc = launchAuthorizedAtUtc;
        SchemaVersion = schemaVersion;
        _transitionHistory.AddRange(transitionHistory);
    }
}
