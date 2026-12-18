using KoreDiplomat.Module.Models;

namespace KoreDiplomat.Module.Services;

public interface IDiplomatService
{
    /// <summary>
    /// Submit a sovereign request (Inquiry | FreezeRequest | MutualAid | TreatyOverride).
    /// Enforcement chain: KoreNation entitlement → Sentinel evidence → LICK sign decision.
    /// Returns the request ID for tracking.
    /// </summary>
    Task<SovereignDecision> SubmitRequestAsync(SovereignRequest request, CancellationToken ct = default);

    /// <summary>Get a sovereign request by ID.</summary>
    Task<SovereignRequest?> GetRequestAsync(string requestId, CancellationToken ct = default);

    /// <summary>
    /// Issue a decision on a pending sovereign request.
    /// LICK signature required for Approved and TreatyOverride outcomes.
    /// Emits SOVEREIGN_DECISION_ISSUED to control plane.
    /// </summary>
    Task<SovereignDecision> IssueDecisionAsync(string requestId, SovereignDecision decision, CancellationToken ct = default);
}
