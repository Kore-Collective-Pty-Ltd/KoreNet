using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Implementation of card token signer using HMAC-SHA256.
/// Provides anti-spoof protection for Adaptive Card submissions.
/// </summary>
public sealed class CardTokenSigner : ICardTokenSigner
{
    private readonly TeamsOptions _options;
    private readonly ILogger<CardTokenSigner> _logger;
    private readonly IMemoryCache _nonceCache;
    private readonly byte[] _hmacKey;

    public CardTokenSigner(
        IOptions<TeamsOptions> options,
        ILogger<CardTokenSigner> logger,
        IMemoryCache nonceCache)
    {
        _options = options.Value;
        _logger = logger;
        _nonceCache = nonceCache;

        // Initialize HMAC key from secret
        var secret = _options.CardSecurity.HmacSecret;
        if (string.IsNullOrEmpty(secret))
        {
            _logger.LogWarning("HMAC secret not configured, using default key (NOT FOR PRODUCTION)");
            secret = "default-korenet-teams-hmac-secret-change-in-production";
        }

        _hmacKey = SHA256.HashData(Encoding.UTF8.GetBytes(secret));
    }

    /// <inheritdoc />
    public string CreateToken(Guid caseId, string action, Guid correlationId, int? ttlSeconds = null)
    {
        var payload = new CardTokenPayload
        {
            Version = 1,
            CaseId = caseId.ToString(),
            Action = action,
            CorrelationId = correlationId.ToString(),
            Expiration = DateTimeOffset.UtcNow.AddSeconds(ttlSeconds ?? _options.CardSecurity.TokenTtlSeconds).ToUnixTimeSeconds(),
            Nonce = GenerateNonce()
        };

        return CreateToken(payload);
    }

    /// <inheritdoc />
    public string CreateToken(CardTokenPayload payload)
    {
        // Validate TTL bounds
        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var ttl = payload.Expiration - now;

        if (ttl < _options.CardSecurity.MinTokenTtlSeconds)
        {
            payload.Expiration = now + _options.CardSecurity.MinTokenTtlSeconds;
        }
        else if (ttl > _options.CardSecurity.MaxTokenTtlSeconds)
        {
            payload.Expiration = now + _options.CardSecurity.MaxTokenTtlSeconds;
        }

        // Ensure nonce is set
        if (string.IsNullOrEmpty(payload.Nonce))
        {
            payload.Nonce = GenerateNonce();
        }

        // Serialize payload to canonical JSON
        var payloadJson = JsonSerializer.Serialize(payload, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            WriteIndented = false
        });

        // Compute HMAC signature
        var signature = ComputeHmacSignature(payloadJson);

        // Combine payload and signature
        var payloadBase64 = Convert.ToBase64String(Encoding.UTF8.GetBytes(payloadJson));
        var token = $"{payloadBase64}.{signature}";

        _logger.LogDebug("Created card token for case {CaseId}, action {Action}", payload.CaseId, payload.Action);

        return token;
    }

    /// <inheritdoc />
    public CardTokenVerificationResponse VerifyToken(string token, Guid expectedCaseId, string expectedAction)
    {
        var response = VerifyToken(token);

        if (!response.IsValid)
        {
            return response;
        }

        // Validate case ID matches
        if (response.Payload?.CaseId != expectedCaseId.ToString())
        {
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Case ID mismatch"
            };
        }

        // Validate action matches
        if (!string.Equals(response.Payload?.Action, expectedAction, StringComparison.OrdinalIgnoreCase))
        {
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Action mismatch"
            };
        }

        return response;
    }

    /// <inheritdoc />
    public CardTokenVerificationResponse VerifyToken(string token)
    {
        if (string.IsNullOrEmpty(token))
        {
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Token is empty"
            };
        }

        try
        {
            // Split token into payload and signature
            var parts = token.Split('.');
            if (parts.Length != 2)
            {
                return new CardTokenVerificationResponse
                {
                    IsValid = false,
                    Error = "Invalid token format"
                };
            }

            var payloadBase64 = parts[0];
            var providedSignature = parts[1];

            // Decode payload
            var payloadJson = Encoding.UTF8.GetString(Convert.FromBase64String(payloadBase64));

            // Verify signature
            var expectedSignature = ComputeHmacSignature(payloadJson);
            if (!CryptographicOperations.FixedTimeEquals(
                Encoding.UTF8.GetBytes(providedSignature),
                Encoding.UTF8.GetBytes(expectedSignature)))
            {
                _logger.LogWarning("Card token signature verification failed");
                return new CardTokenVerificationResponse
                {
                    IsValid = false,
                    Error = "Invalid signature"
                };
            }

            // Deserialize payload
            var payload = JsonSerializer.Deserialize<CardTokenPayload>(payloadJson, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            if (payload == null)
            {
                return new CardTokenVerificationResponse
                {
                    IsValid = false,
                    Error = "Failed to deserialize payload"
                };
            }

            // Check expiration
            var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            if (payload.Expiration < now)
            {
                _logger.LogWarning("Card token expired at {Expiration}, current time {Now}",
                    payload.Expiration, now);
                return new CardTokenVerificationResponse
                {
                    IsValid = false,
                    Error = "Token expired"
                };
            }

            // Check nonce (replay protection)
            if (!string.IsNullOrEmpty(payload.Nonce))
            {
                var nonceKey = $"card_nonce:{payload.Nonce}";
                if (_nonceCache.TryGetValue(nonceKey, out _))
                {
                    _logger.LogWarning("Card token nonce already used: {Nonce}", payload.Nonce[..8]);
                    return new CardTokenVerificationResponse
                    {
                        IsValid = false,
                        Error = "Token already used (replay detected)"
                    };
                }

                // Mark nonce as used
                var expiration = DateTimeOffset.FromUnixTimeSeconds(payload.Expiration);
                _nonceCache.Set(nonceKey, true, expiration.AddMinutes(_options.CardSecurity.NonceCacheExpirationMinutes));
            }

            _logger.LogDebug("Card token verified successfully for case {CaseId}, action {Action}",
                payload.CaseId, payload.Action);

            return new CardTokenVerificationResponse
            {
                IsValid = true,
                Payload = payload
            };
        }
        catch (FormatException ex)
        {
            _logger.LogWarning(ex, "Card token base64 decoding failed");
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Invalid token encoding"
            };
        }
        catch (JsonException ex)
        {
            _logger.LogWarning(ex, "Card token JSON parsing failed");
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Invalid token payload"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Card token verification failed with unexpected error");
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Token verification failed"
            };
        }
    }

    /// <inheritdoc />
    public async Task<bool> IsNonceUsedAsync(string nonce)
    {
        var nonceKey = $"card_nonce:{nonce}";
        return await Task.FromResult(_nonceCache.TryGetValue(nonceKey, out _));
    }

    /// <inheritdoc />
    public async Task MarkNonceUsedAsync(string nonce, DateTimeOffset expirationTime)
    {
        var nonceKey = $"card_nonce:{nonce}";
        _nonceCache.Set(nonceKey, true, expirationTime.AddMinutes(_options.CardSecurity.NonceCacheExpirationMinutes));
        await Task.CompletedTask; // Production: async operation completed
    }

    /// <inheritdoc />
    public async Task<int> CleanupExpiredNoncesAsync(CancellationToken cancellationToken = default)
    {
        // Memory cache handles expiration automatically
        // This method is a no-op for in-memory cache but could be implemented
        // for distributed cache scenarios
        await Task.CompletedTask; // Production: async operation completed
        return 0;
    }

    /// <inheritdoc />
    public string GenerateNonce()
    {
        var nonceBytes = new byte[_options.CardSecurity.NonceLength];
        RandomNumberGenerator.Fill(nonceBytes);
        return Convert.ToBase64String(nonceBytes);
    }

    private string ComputeHmacSignature(string data)
    {
        using var hmac = new HMACSHA256(_hmacKey);
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToBase64String(hash);
    }

    /// <inheritdoc />
    public async Task<CardTokenValidationResult> ValidateTokenAsync(string token)
    {
        var result = VerifyToken(token);
        await Task.CompletedTask; // Production: async operation completed
        return result.IsValid
            ? CardTokenValidationResult.Success()
            : CardTokenValidationResult.Failure(result.Error ?? "Token validation failed");
    }

    /// <inheritdoc />
    public async Task<string> GenerateTokenAsync(Guid caseId, string action, Guid correlationId)
    {
        var token = CreateToken(caseId, action, correlationId);
        await Task.CompletedTask; // Production: async operation completed
        return token;
    }
}
