using KoreNation.Genesis.Module.Domain;
using KoreNation.Genesis.Module.Enums;

namespace KoreNation.Genesis.Module.Services;

// ══════════════════════════════════════════════════════════════════════════════
// INTENT & SAFETY HEADER
//
// What it does:
//   IKoreNationGenesisOrchestrator drives the KoreNation genesis state machine
//   from DORMANT through to LIVE, coordinating:
//     1. Genesis Block 07 anchoring (via GenesisBlock07.Module)
//     2. Participant enrollment and certification (via KoreID)
//     3. Settlement corridor activation (via KORS + KoreNet.Connectivity.Core)
//     4. S.A.T.O.S.H.I. pre-flight arming
//     5. Final multi-sig launch authorization (Commander + Operator + Treasurer)
//
// Key invariants:
//   - State can only advance forward (except SUSPENDED → resume).
//   - Every transition is anchored to KoreChain before it is applied locally.
//   - HALTED is irreversible without DAO governance.
//   - Emergency suspension requires multi-sig (≥2 of Commander/Operator/Treasurer).
//   - LIVE requires all required participants active AND all required corridors active.
//
// Threat assumptions:
//   - Callers may be compromised. Validate all inputs. Check authorization on every call.
//   - State transitions may be replayed — use idempotency keys.
//   - KoreChain anchoring may fail transiently — do not advance local state until anchor confirmed.
//   - Clock skew exists — use CorrelationId for event ordering, not timestamps alone.
// ══════════════════════════════════════════════════════════════════════════════

/// <summary>Request to anchor the genesis block and begin the genesis process.</summary>
public sealed record GenesisAnchorRequest(
    string CorrelationId,
    string IdempotencyKey,
    string CommanderKoreId,
    string OperatorKoreId,
    string TreasurerKoreId,
    string NetworkName,
    string NetworkDescription,
    IReadOnlyDictionary<string, string>? Metadata = null
);

/// <summary>Request to enroll a participant.</summary>
public sealed record ParticipantEnrollmentRequest(
    string CorrelationId,
    string IdempotencyKey,
    string RequestingKoreId,
    string ParticipantDisplayName,
    ParticipantRole Role,
    string CertificateThumbprint,
    string KoreIdVerificationRef,
    IReadOnlyDictionary<string, string>? Metadata = null
);

/// <summary>Request to activate the S.A.T.O.S.H.I. settlement engine pre-flight.</summary>
public sealed record SatoshiArmRequest(
    string CorrelationId,
    string IdempotencyKey,
    string RequestingKoreId
);

/// <summary>Request to authorize and execute the final LIVE launch. Requires multi-sig.</summary>
public sealed record LaunchAuthorizationRequest(
    string CorrelationId,
    string IdempotencyKey,
    string CommanderKoreId,
    string OperatorKoreId,
    string TreasurerKoreId,
    string LaunchRationale,
    /// <summary>
    /// LICK-signed hash of (ContextId + NetworkName + "AUTHORIZE_LIVE" + CorrelationId).
    /// Each signatory signs independently; all three are required.
    /// </summary>
    string CommanderSignature,
    string OperatorSignature,
    string TreasurerSignature
);

/// <summary>Request to suspend the network (emergency). Requires ≥2 multi-sig.</summary>
public sealed record EmergencySuspensionRequest(
    string CorrelationId,
    string IdempotencyKey,
    string Reason,
    IReadOnlyList<string> AuthorizingKoreIds,
    IReadOnlyList<string> Signatures
);

/// <summary>Result of any genesis operation.</summary>
public sealed record GenesisOperationResult(
    bool Success,
    string CorrelationId,
    KoreNationGenesisState? NewState,
    string? ErrorCode,
    string? ErrorMessage,
    IReadOnlyDictionary<string, string>? Details = null
);

/// <summary>
/// Orchestrates the full KoreNation genesis lifecycle.
/// All methods are idempotent when called with the same IdempotencyKey.
/// All methods emit structured audit events.
/// All state-advancing methods require KoreChain anchor confirmation before local state is applied.
/// </summary>
public interface IKoreNationGenesisOrchestrator
{
    /// <summary>
    /// Anchors Genesis Block 07 and transitions from DORMANT → GENESIS_ANCHORED.
    /// Requires all three signatories: Commander, Operator, Treasurer.
    /// Idempotent: same IdempotencyKey returns the same result without re-anchoring.
    /// </summary>
    Task<GenesisOperationResult> AnchorGenesisAsync(
        GenesisAnchorRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Enrolls a participant and advances their state through the certification pipeline.
    /// If this participant completes the required set, transitions PARTICIPANTS_ENROLLING → PARTICIPANTS_ENROLLED.
    /// </summary>
    Task<GenesisOperationResult> EnrollParticipantAsync(
        ParticipantEnrollmentRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Returns the current state of a participant.
    /// </summary>
    Task<KoreNationParticipant?> GetParticipantAsync(string koreId, CancellationToken ct = default);

    /// <summary>
    /// Returns all enrolled participants for the current genesis context.
    /// </summary>
    Task<IReadOnlyList<KoreNationParticipant>> GetAllParticipantsAsync(CancellationToken ct = default);

    /// <summary>
    /// Arms the S.A.T.O.S.H.I. settlement engine (pre-flight).
    /// Only callable from CORRIDORS_ACTIVE state.
    /// Runs pre-flight checks: corridor health, ledger alignment, idempotency store readiness.
    /// </summary>
    Task<GenesisOperationResult> ArmSatoshiAsync(
        SatoshiArmRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Executes the final launch authorization. Transitions SATOSHI_ARMED → LIVE.
    /// Requires valid multi-sig from Commander + Operator + Treasurer.
    /// This is the point of no return for normal operation.
    /// </summary>
    Task<GenesisOperationResult> AuthorizeLaunchAsync(
        LaunchAuthorizationRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Emergency suspension. Requires ≥2 multi-sig from {Commander, Operator, Treasurer}.
    /// Halts all new transaction acceptance. Existing in-flight transactions are safely wound down.
    /// </summary>
    Task<GenesisOperationResult> SuspendEmergencyAsync(
        EmergencySuspensionRequest request,
        CancellationToken ct = default);

    /// <summary>
    /// Returns the current genesis context (state, history, participants).
    /// </summary>
    Task<KoreNationGenesisContext> GetContextAsync(CancellationToken ct = default);

    /// <summary>
    /// Returns the full transition history for audit purposes.
    /// </summary>
    Task<IReadOnlyList<KoreNationGenesisTransition>> GetTransitionHistoryAsync(CancellationToken ct = default);
}
