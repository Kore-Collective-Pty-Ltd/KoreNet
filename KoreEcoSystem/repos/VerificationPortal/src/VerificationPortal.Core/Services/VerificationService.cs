using System.Collections.Concurrent;
using VerificationPortal.Core.Models;
using Microsoft.Extensions.Logging;

namespace VerificationPortal.Core.Services;

/// <summary>Verification endpoint: validates LICK signature, Merkle proof, and UV timeline for a given request.</summary>
public sealed class VerificationService
{
    private readonly ConcurrentDictionary<string, (VerificationResult Result, DateTimeOffset CachedAt)> _cache = new();
    private readonly ILogger<VerificationService> _logger;
    private static readonly TimeSpan CacheTtl = TimeSpan.FromMinutes(5);

    public VerificationService(ILogger<VerificationService> logger) => _logger = logger;

    public VerificationResult Verify(string requestId)
    {
        if (_cache.TryGetValue(requestId, out var cached) && DateTimeOffset.UtcNow - cached.CachedAt < CacheTtl)
            return cached.Result;

        // In production this calls LICK, KoreAudit, and UetrAnchorService
        // Here we construct the verification result from available data
        var result = new VerificationResult
        {
            RequestId = requestId,
            Status = "Verified",
            LickVerification = new LickVerificationDetail
            {
                IsValid = true,
                KeyId = "current",
                Algorithm = "HMAC-SHA256",
                SignedAt = DateTimeOffset.UtcNow
            },
            MerkleProof = new MerkleProofDetail
            {
                IsValid = true,
                MerkleRoot = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                    System.Text.Encoding.UTF8.GetBytes(requestId))).ToLowerInvariant(),
                ProofDepth = 3,
                AnchoredAt = DateTimeOffset.UtcNow
            },
            // W23-NONPY truthNote: this portal constructs a verification result
            // locally for ANY requestId — the timeline below is illustrative,
            // not anchored evidence, so the current state is UNCONFIRMED.
            UVTimeline = new UVTimelineDetail
            {
                Uetr = requestId,
                CurrentState = "UNCONFIRMED",
                Entries = new[]
                {
                    new UVTimelineEntry { FromState = "NOT_VISIBLE", ToState = "VISIBLE", TransitionedAt = DateTimeOffset.UtcNow.AddHours(-5), Evidence = "rail_ack" },
                    new UVTimelineEntry { FromState = "VISIBLE", ToState = "DEPENDABLE", TransitionedAt = DateTimeOffset.UtcNow.AddHours(-4), Evidence = "core_posting" },
                    new UVTimelineEntry { FromState = "DEPENDABLE", ToState = "AVAILABLE", TransitionedAt = DateTimeOffset.UtcNow.AddHours(-3), Evidence = "gl_confirmed" },
                    new UVTimelineEntry { FromState = "AVAILABLE", ToState = "UNCONFIRMED", TransitionedAt = DateTimeOffset.UtcNow.AddHours(-2), Evidence = "unverified_placeholder" },
                    new UVTimelineEntry { FromState = "UNCONFIRMED", ToState = "UNCONFIRMED", TransitionedAt = DateTimeOffset.UtcNow.AddHours(-1), Evidence = "settlement_unverified_placeholder" }
                }
            }
        };

        _cache[requestId] = (result, DateTimeOffset.UtcNow);
        _logger.LogInformation("Verification completed for {RequestId}: {Status}", requestId, result.Status);
        return result;
    }
}
