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
/// Implementation of card token signer using HMAC-SHA256.
/// Provides anti-spoof protection for Adaptive Card submissions.
/// </summary>
public sealed class CardTokenSigner : ICardTokenSigner
{
    private readonly TeamsOptions _options;
    private readonly ILogger<CardTokenSigner> _logger;
    private readonly ITeamsCardNonceStore _nonceStore;
    private readonly byte[] _hmacKey;

    public CardTokenSigner(
        IOptions<TeamsOptions> options,
        ILogger<CardTokenSigner> logger,
        ITeamsCardNonceStore nonceStore)
    {
        _options = options.Value;
        _logger = logger;
        _nonceStore = nonceStore;

        // Initialize HMAC key from secret
        var secret = _options.CardSecurity.HmacSecret;
        if (string.IsNullOrEmpty(secret))
        {
            throw new InvalidOperationException("Teams card signing secret must be configured");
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
        return VerifyCore(token, expectedCaseId, expectedAction);
    }

    /// <inheritdoc />
    public CardTokenVerificationResponse VerifyToken(string token) => VerifyCore(token, null, null);

    public string CreateApprovalToken(TeamsApprovalDto approval)
    {
        if (approval.Id == Guid.Empty || approval.CaseId == Guid.Empty
            || approval.CorrelationId == Guid.Empty || string.IsNullOrWhiteSpace(approval.ActionHash))
            throw new ArgumentException("A persisted approval identity and action hash are required", nameof(approval));

        return CreateToken(new CardTokenPayload
        {
            CaseId = approval.CaseId.ToString(), Action = "approval",
            CorrelationId = approval.CorrelationId.ToString(), ApprovalId = approval.Id.ToString(),
            ActionHash = approval.ActionHash,
            Expiration = DateTimeOffset.UtcNow.AddSeconds(_options.CardSecurity.TokenTtlSeconds).ToUnixTimeSeconds()
        });
    }

    public CardTokenVerificationResponse VerifyApprovalToken(
        string token, TeamsApprovalDto approval, Guid authenticatedActorId)
    {
        if (authenticatedActorId == Guid.Empty || approval.Id == Guid.Empty
            || approval.CaseId == Guid.Empty || approval.CorrelationId == Guid.Empty
            || string.IsNullOrWhiteSpace(approval.ActionHash))
            return new CardTokenVerificationResponse { IsValid = false, Error = "Approval and authenticated actor are required" };
        return VerifyCore(token, approval.CaseId, "approval", approval, authenticatedActorId);
    }

    private CardTokenVerificationResponse VerifyCore(string token, Guid? expectedCaseId, string? expectedAction,
        TeamsApprovalDto? approval = null, Guid? authenticatedActorId = null)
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
            if (payload.Expiration <= now)
            {
                _logger.LogWarning("Card token expired at {Expiration}, current time {Now}",
                    payload.Expiration, now);
                return new CardTokenVerificationResponse
                {
                    IsValid = false,
                    Error = "Token expired"
                };
            }

            if (expectedCaseId.HasValue && payload.CaseId != expectedCaseId.Value.ToString())
                return new CardTokenVerificationResponse { IsValid = false, Error = "Case ID mismatch" };
            if (expectedAction is not null && !string.Equals(payload.Action, expectedAction, StringComparison.OrdinalIgnoreCase))
                return new CardTokenVerificationResponse { IsValid = false, Error = "Action mismatch" };
            if (string.IsNullOrWhiteSpace(payload.Nonce))
                return new CardTokenVerificationResponse { IsValid = false, Error = "Card nonce is required" };
            if (approval is not null && (payload.ApprovalId != approval.Id.ToString()
                || payload.CorrelationId != approval.CorrelationId.ToString()
                || !string.Equals(payload.ActionHash, approval.ActionHash, StringComparison.Ordinal)))
                return new CardTokenVerificationResponse { IsValid = false, Error = "Approval request mismatch" };
            var nonceKey = approval is null ? payload.Nonce : JsonSerializer.Serialize(new
            {
                purpose = "approval-decision", approvalId = approval.Id, nonce = payload.Nonce,
                actorId = authenticatedActorId
            });
            var expiration = DateTimeOffset.FromUnixTimeSeconds(payload.Expiration);
            if (!_nonceStore.TryConsume(nonceKey, expiration.AddMinutes(_options.CardSecurity.NonceCacheExpirationMinutes)))
                return new CardTokenVerificationResponse { IsValid = false, Error = "Token already used (replay detected)" };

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
            _logger.LogError("Card token verification failed; source=teams-card-token severity=HIGH timestampUtc={TimestampUtc} correlationId={CorrelationId} errorType={ErrorType}",
                DateTime.UtcNow, Guid.NewGuid(), ex.GetType().Name);
            return new CardTokenVerificationResponse
            {
                IsValid = false,
                Error = "Token verification failed"
            };
        }
    }

    /// <inheritdoc />
    public Task<bool> IsNonceUsedAsync(string nonce)
    {
        return Task.FromResult(_nonceStore.Contains(nonce));
    }

    /// <inheritdoc />
    public Task MarkNonceUsedAsync(string nonce, DateTimeOffset expirationTime)
    {
        if (!_nonceStore.TryConsume(nonce, expirationTime.AddMinutes(_options.CardSecurity.NonceCacheExpirationMinutes)))
            throw new InvalidOperationException("Card nonce already consumed or expired");
        return Task.CompletedTask;
    }

    /// <inheritdoc />
    public Task<int> CleanupExpiredNoncesAsync(CancellationToken cancellationToken = default)
    {
        return _nonceStore.CleanupAsync(cancellationToken);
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
        return result.IsValid
            ? CardTokenValidationResult.Success()
            : CardTokenValidationResult.Failure(result.Error ?? "Token validation failed");
    }

    /// <inheritdoc />
    public async Task<string> GenerateTokenAsync(Guid caseId, string action, Guid correlationId)
    {
        var token = CreateToken(caseId, action, correlationId);
        return token;
    }
}
