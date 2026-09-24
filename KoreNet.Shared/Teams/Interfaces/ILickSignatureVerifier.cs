using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for LICK signature verification.
/// Validates signatures for Sentinel execution gating.
/// </summary>
public interface ILickSignatureVerifier
{
    /// <summary>
    /// Verifies a LICK signature for an execution request.
    /// </summary>
    /// <param name="request">Verification request containing signature and action details</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Verification response</returns>
    Task<LickVerificationResponse> VerifySignatureAsync(
        LickVerificationRequest request,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Verifies a LICK signature with explicit parameters.
    /// </summary>
    /// <param name="signature">The signature to verify</param>
    /// <param name="caseId">Case ID</param>
    /// <param name="action">Action being executed</param>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="uetr">Universal End-to-End Transaction Reference</param>
    /// <param name="timestamp">Signature timestamp</param>
    /// <param name="actorId">Actor ID (Sentinel user)</param>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Verification response</returns>
    Task<LickVerificationResponse> VerifySignatureAsync(
        string signature,
        Guid caseId,
        string action,
        Guid? koreId,
        Guid? uetr,
        DateTimeOffset timestamp,
        string actorId,
        CancellationToken cancellationToken = default);

    /// <summary>
    /// Validates signature freshness (within acceptable time window).
    /// </summary>
    /// <param name="signatureTimestamp">Timestamp from the signature</param>
    /// <returns>True if signature is fresh</returns>
    bool IsSignatureFresh(DateTimeOffset signatureTimestamp);

    /// <summary>
    /// Computes the action hash for verification.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="action">Action name</param>
    /// <param name="koreId">KoreNet internal ID</param>
    /// <param name="uetr">Universal End-to-End Transaction Reference</param>
    /// <param name="timestamp">Timestamp</param>
    /// <returns>Action hash</returns>
    string ComputeActionHash(
        Guid caseId,
        string action,
        Guid? koreId,
        Guid? uetr,
        DateTimeOffset timestamp);

    /// <summary>
    /// Checks if the LICK service is healthy.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>True if service is healthy</returns>
    Task<bool> IsHealthyAsync(CancellationToken cancellationToken = default);
}
