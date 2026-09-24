using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of LICK signature verifier.
/// Validates signatures for Sentinel execution gating.
/// </summary>
public sealed class LickSignatureVerifier : ILickSignatureVerifier
{
    private readonly TeamsOptions _options;
    private readonly ILogger<LickSignatureVerifier> _logger;
    private readonly HttpClient _httpClient;

    public LickSignatureVerifier(
        IOptions<TeamsOptions> options,
        ILogger<LickSignatureVerifier> logger,
        IHttpClientFactory httpClientFactory)
    {
        _options = options.Value;
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("LickService");
        _httpClient.BaseAddress = new Uri(_options.Lick.BaseUrl);
        _httpClient.Timeout = TimeSpan.FromSeconds(_options.Lick.TimeoutSeconds);
    }

    /// <inheritdoc />
    public async Task<LickVerificationResponse> VerifySignatureAsync(
        LickVerificationRequest request,
        CancellationToken cancellationToken = default)
    {
        return await VerifySignatureAsync(
            request.Signature,
            request.CaseId,
            request.Action,
            request.KoreId,
            request.Uetr,
            request.Timestamp,
            request.ActorId,
            cancellationToken);
    }

    /// <inheritdoc />
    public async Task<LickVerificationResponse> VerifySignatureAsync(
        string signature,
        Guid caseId,
        string action,
        Guid? koreId,
        Guid? uetr,
        DateTimeOffset timestamp,
        string actorId,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Verifying LICK signature for case {CaseId}, action {Action}, actor {ActorId}",
                caseId, action, actorId);

            // Check signature freshness
            if (!IsSignatureFresh(timestamp))
            {
                _logger.LogWarning("LICK signature expired for case {CaseId}, timestamp {Timestamp}", caseId, timestamp);
                return new LickVerificationResponse
                {
                    IsValid = false,
                    Status = "EXPIRED",
                    Error = "Signature timestamp is outside the acceptable window"
                };
            }

            // Compute expected action hash
            var expectedHash = ComputeActionHash(caseId, action, koreId, uetr, timestamp);

            // Call LICK service for verification
            var verificationRequest = new
            {
                signature,
                caseId = caseId.ToString(),
                action,
                koreId = koreId?.ToString(),
                uetr = uetr?.ToString(),
                timestamp = timestamp.ToUnixTimeSeconds(),
                actorId,
                expectedHash
            };

            var response = await _httpClient.PostAsJsonAsync(
                "/api/v1/verify",
                verificationRequest,
                cancellationToken);

            if (!response.IsSuccessStatusCode)
            {
                var errorContent = await response.Content.ReadAsStringAsync(cancellationToken);
                _logger.LogWarning("LICK verification failed with status {StatusCode}: {Error}",
                    response.StatusCode, errorContent);

                return new LickVerificationResponse
                {
                    IsValid = false,
                    Status = "VERIFICATION_FAILED",
                    Error = $"LICK service returned {response.StatusCode}"
                };
            }

            var result = await response.Content.ReadFromJsonAsync<LickVerificationResult>(cancellationToken);

            if (result == null)
            {
                return new LickVerificationResponse
                {
                    IsValid = false,
                    Status = "INVALID_RESPONSE",
                    Error = "LICK service returned invalid response"
                };
            }

            if (!result.Valid)
            {
                _logger.LogWarning("LICK signature invalid for case {CaseId}: {Reason}", caseId, result.Reason);
                return new LickVerificationResponse
                {
                    IsValid = false,
                    Status = "INVALID",
                    Error = result.Reason ?? "Signature verification failed"
                };
            }

            _logger.LogInformation("LICK signature verified successfully for case {CaseId}, actor {ActorId}",
                caseId, actorId);

            return new LickVerificationResponse
            {
                IsValid = true,
                Status = "VERIFIED",
                ActorId = actorId,
                SignatureTimestamp = timestamp
            };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Failed to connect to LICK service for case {CaseId}", caseId);
            return new LickVerificationResponse
            {
                IsValid = false,
                Status = "SERVICE_UNAVAILABLE",
                Error = "Unable to connect to LICK verification service"
            };
        }
        catch (TaskCanceledException ex) when (ex.InnerException is TimeoutException)
        {
            _logger.LogError(ex, "LICK verification timed out for case {CaseId}", caseId);
            return new LickVerificationResponse
            {
                IsValid = false,
                Status = "TIMEOUT",
                Error = "LICK verification request timed out"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Unexpected error during LICK verification for case {CaseId}", caseId);
            return new LickVerificationResponse
            {
                IsValid = false,
                Status = "ERROR",
                Error = "Unexpected error during signature verification"
            };
        }
    }

    /// <inheritdoc />
    public bool IsSignatureFresh(DateTimeOffset signatureTimestamp)
    {
        var now = DateTimeOffset.UtcNow;
        var age = now - signatureTimestamp;
        var maxAge = TimeSpan.FromSeconds(_options.Lick.FreshnessWindowSeconds);

        if (age < TimeSpan.Zero)
        {
            // Signature is in the future - allow small clock skew
            return age > TimeSpan.FromMinutes(-5);
        }

        return age <= maxAge;
    }

    /// <inheritdoc />
    public string ComputeActionHash(
        Guid caseId,
        string action,
        Guid? koreId,
        Guid? uetr,
        DateTimeOffset timestamp)
    {
        var payload = new StringBuilder();
        payload.Append(caseId.ToString("N"));
        payload.Append('|');
        payload.Append(action.ToUpperInvariant());
        payload.Append('|');
        payload.Append(koreId?.ToString("N") ?? "null");
        payload.Append('|');
        payload.Append(uetr?.ToString("N") ?? "null");
        payload.Append('|');
        payload.Append(timestamp.ToUnixTimeSeconds());

        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload.ToString()));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }

    /// <inheritdoc />
    public async Task<bool> IsHealthyAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var response = await _httpClient.GetAsync("/health", cancellationToken);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "LICK service health check failed");
            return false;
        }
    }

    private sealed class LickVerificationResult
    {
        public bool Valid { get; set; }
        public string? Reason { get; set; }
        public string? ActorId { get; set; }
        public long? Timestamp { get; set; }
    }
}
