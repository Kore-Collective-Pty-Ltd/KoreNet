using KoreNet.Activation.Models;

namespace KoreNet.Activation.Services;

/// <summary>
/// Activation service interface for Phase 2 state machine operations
/// Version: 7777.7.7 - Bank-Grade Ledger Posting Logic
/// </summary>
public interface IActivationService
{
    /// <summary>
    /// Start activation process (GENESIS_LOCKED -> ACTIVATION_PENDING)
    /// </summary>
    Task<ActivationResponse> StartActivationAsync(ActivationStartRequest request, CancellationToken ct = default);

    /// <summary>
    /// Complete activation process (ACTIVATION_PENDING -> ACTIVE)
    /// </summary>
    Task<ActivationResponse> CompleteActivationAsync(ActivationCompleteRequest request, CancellationToken ct = default);

    /// <summary>
    /// Get current activation status for an epoch
    /// </summary>
    Task<ActivationStatusResponse> GetActivationStatusAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Get activation history for an epoch
    /// </summary>
    Task<List<ActivationHistoryEntry>> GetActivationHistoryAsync(string epochId, int limit = 100, CancellationToken ct = default);

    /// <summary>
    /// Check if posting is allowed for an epoch
    /// </summary>
    Task<bool> IsPostingAllowedAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Suspend activation (ACTIVE -> SUSPENDED)
    /// </summary>
    Task<ActivationResponse> SuspendActivationAsync(string epochId, string suspendedBy, string reason, CancellationToken ct = default);

    /// <summary>
    /// Resume activation (SUSPENDED -> ACTIVE)
    /// </summary>
    Task<ActivationResponse> ResumeActivationAsync(string epochId, string resumedBy, string reason, CancellationToken ct = default);

    /// <summary>
    /// Deactivate epoch (ACTIVE/SUSPENDED -> DEACTIVATED)
    /// </summary>
    Task<ActivationResponse> DeactivateAsync(string epochId, string deactivatedBy, string reason, CancellationToken ct = default);
}
