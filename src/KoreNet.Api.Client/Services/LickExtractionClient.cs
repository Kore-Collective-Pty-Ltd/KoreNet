using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Api.Client.Abstractions;
using KoreNet.Api.Client.Configuration;
using KoreNet.Api.Client.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.Api.Client.Services;

public interface ILickExtractionClient
{
    Task<LickExtractionInitiationResult> InitiateLickExtractionUsdtAsync(
        string vaultId,
        string destinationAddress,
        LickExtractionWhitelistInput whitelist,
        CancellationToken cancellationToken = default);

    /// <summary>Uses <see cref="LickExtractionClientOptions.UsdtVaultId"/> from configuration.</summary>
    Task<LickExtractionInitiationResult> InitiateConfiguredUsdtExtractionAsync(
        string destinationAddress,
        LickExtractionWhitelistInput whitelist,
        CancellationToken cancellationToken = default);
}

/// <summary>
/// Production-capable KoreNet client for sovereign LICK USDT liquidity extractions.
/// </summary>
public sealed class LickExtractionClient : ILickExtractionClient
{
    public const string UsdtAsset = "USDT";

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull,
        WriteIndented = false
    };

    private readonly HttpClient _httpClient;
    private readonly IJwtProvider _jwtProvider;
    private readonly ILickEnvelopeProvider _lickEnvelopeProvider;
    private readonly IWhitelistService _whitelistService;
    private readonly LickExtractionClientOptions _options;
    private readonly ILogger<LickExtractionClient> _logger;

    public LickExtractionClient(
        HttpClient httpClient,
        IJwtProvider jwtProvider,
        ILickEnvelopeProvider lickEnvelopeProvider,
        IWhitelistService whitelistService,
        IOptions<LickExtractionClientOptions> options,
        ILogger<LickExtractionClient> logger)
    {
        _httpClient = httpClient;
        _jwtProvider = jwtProvider;
        _lickEnvelopeProvider = lickEnvelopeProvider;
        _whitelistService = whitelistService;
        _options = options.Value;
        _logger = logger;
    }

    public Task<LickExtractionInitiationResult> InitiateConfiguredUsdtExtractionAsync(
        string destinationAddress,
        LickExtractionWhitelistInput whitelist,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(_options.UsdtVaultId))
            throw new LickExtractionValidationException("UsdtVaultId is not configured.");

        return InitiateLickExtractionUsdtAsync(
            _options.UsdtVaultId,
            destinationAddress,
            whitelist,
            cancellationToken);
    }

    public async Task<LickExtractionInitiationResult> InitiateLickExtractionUsdtAsync(
        string vaultId,
        string destinationAddress,
        LickExtractionWhitelistInput whitelist,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(vaultId);
        ArgumentException.ThrowIfNullOrWhiteSpace(destinationAddress);
        ArgumentNullException.ThrowIfNull(whitelist);
        ArgumentException.ThrowIfNullOrWhiteSpace(whitelist.DestinationLabel);

        var correlationId = Guid.NewGuid().ToString("D");
        var maskedVaultId = MaskIdentifier(vaultId);

        var whitelistResult = await _whitelistService.ValidateDestinationAsync(
            destinationAddress,
            _options.UsdtNetwork,
            cancellationToken);

        if (!whitelistResult.IsWhitelisted || string.IsNullOrWhiteSpace(whitelistResult.WhitelistProofId))
        {
            _logger.LogWarning(
                "LICK extraction blocked by whitelist validation. CorrelationId={CorrelationId} VaultId={VaultId} DestinationLabel={DestinationLabel} Amount={Amount} Asset={Asset}",
                correlationId,
                maskedVaultId,
                whitelist.DestinationLabel,
                FormatAmount(_options.UsdtExtractionAmount),
                UsdtAsset);

            throw new LickExtractionValidationException(
                whitelistResult.Error ?? "Destination address is not whitelisted.");
        }

        var uetrSubject = GenerateUetrSubject();
        var requestedBy = string.IsNullOrWhiteSpace(whitelist.RequestedBy)
            ? "korenet-lick-extraction-client"
            : whitelist.RequestedBy;

        var requestPayload = LickExtractionRequest.CreateUsdtExtraction(
            vaultId,
            _options.UsdtExtractionAmount,
            _options.UsdtDecimals,
            destinationAddress,
            whitelistResult.DestinationLabel ?? whitelist.DestinationLabel,
            whitelistResult.WhitelistProofId,
            whitelist.Memo,
            requestedBy,
            correlationId,
            _options.ExtractionType,
            _options.AuthorizedSigners);

        var payloadJson = JsonSerializer.Serialize(requestPayload, JsonOptions);
        var payloadHash = ComputeSha256Hex(payloadJson);

        var jwt = await _jwtProvider.GetBearerTokenAsync(cancellationToken);
        if (string.IsNullOrWhiteSpace(jwt))
        {
            throw new LickExtractionAuthorizationException(
                "JWT is required for LICK extraction write operations.",
                "JWT_REQUIRED");
        }

        var envelope = await _lickEnvelopeProvider.GetSovereignEnvelopeAsync(
            new LickEnvelopeBindingContext
            {
                PayloadCanonicalJson = payloadJson,
                PayloadHashSha256Hex = payloadHash,
                UetrSubject = uetrSubject,
                CorrelationId = correlationId
            },
            cancellationToken);

        if (string.IsNullOrWhiteSpace(envelope.HeaderValue))
        {
            throw new LickExtractionAuthorizationException(
                "LICK-SOVEREIGN envelope is required for LICK extraction write operations.",
                "LICK_REQUIRED");
        }

        _logger.LogInformation(
            "Initiating LICK USDT extraction. CorrelationId={CorrelationId} VaultId={VaultId} DestinationLabel={DestinationLabel} Amount={Amount} Asset={Asset}",
            correlationId,
            maskedVaultId,
            whitelistResult.DestinationLabel ?? whitelist.DestinationLabel,
            FormatAmount(_options.UsdtExtractionAmount),
            UsdtAsset);

        var initiationResponse = await PostExtractionWithRetryAsync(
            payloadJson,
            jwt,
            envelope.HeaderValue,
            correlationId,
            cancellationToken);

        if (!initiationResponse.Success)
        {
            throw new LickExtractionPolicyException(
                initiationResponse.Error ?? initiationResponse.Message ?? "LICK extraction initiation failed.",
                (int)HttpStatusCode.BadRequest);
        }

        var trackingId = initiationResponse.ResolveTrackingId();
        if (string.IsNullOrWhiteSpace(trackingId))
            throw new LickExtractionClientException("LICK extraction response did not include transferId or uetr.");

        _logger.LogInformation(
            "LICK USDT extraction initiated. CorrelationId={CorrelationId} VaultId={VaultId} DestinationLabel={DestinationLabel} Amount={Amount} Asset={Asset} TrackingId={TrackingId}",
            correlationId,
            maskedVaultId,
            whitelistResult.DestinationLabel ?? whitelist.DestinationLabel,
            FormatAmount(_options.UsdtExtractionAmount),
            UsdtAsset,
            trackingId);

        TransferStatusResponse initialStatus;
        try
        {
            initialStatus = await GetTransferStatusAsync(trackingId, jwt, envelope.HeaderValue, correlationId, cancellationToken);
        }
        catch (LickExtractionPolicyException ex) when (ex.StatusCode is 401 or 403)
        {
            _logger.LogWarning(
                "Transfer status query denied (HTTP {StatusCode}). CorrelationId={CorrelationId} TrackingId={TrackingId}",
                ex.StatusCode,
                correlationId,
                trackingId);
            initialStatus = new TransferStatusResponse
            {
                TransferId = trackingId,
                Status = "UNKNOWN",
                Error = "Status query unauthorized; initiation succeeded."
            };
        }
        catch (LickExtractionAuthorizationException ex)
        {
            _logger.LogWarning(
                ex,
                "Transfer status query auth rejected. CorrelationId={CorrelationId} TrackingId={TrackingId}",
                correlationId,
                trackingId);
            initialStatus = new TransferStatusResponse
            {
                TransferId = trackingId,
                Status = "UNKNOWN",
                Error = "Status query unauthorized; initiation succeeded."
            };
        }

        LiquidityBridgeCryptoTransferResponse? walletPayout = null;
        if (_options.EnableLiquidityBridgePayout)
        {
            walletPayout = await PostLiquidityBridgePayoutAsync(
                destinationAddress,
                jwt,
                envelope.HeaderValue,
                correlationId,
                cancellationToken);

            if (!walletPayout.Success)
            {
                throw new LickExtractionClientException(
                    walletPayout.Error ?? "Liquidity bridge USDT payout to wallet failed.");
            }

            _logger.LogInformation(
                "USDT ERC20 wallet payout submitted. CorrelationId={CorrelationId} PayoutTransferId={PayoutTransferId} BlockchainTxId={BlockchainTxId}",
                correlationId,
                walletPayout.TransferId,
                walletPayout.BlockchainTxId ?? "(pending)");
        }

        return new LickExtractionInitiationResult
        {
            CorrelationId = correlationId,
            TrackingId = trackingId,
            Initiated = initiationResponse,
            InitialStatus = initialStatus,
            WalletPayout = walletPayout
        };
    }

    private async Task<LiquidityBridgeCryptoTransferResponse> PostLiquidityBridgePayoutAsync(
        string destinationAddress,
        string jwt,
        string lickHeaderValue,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var payoutRequest = new LiquidityBridgeCryptoTransferRequest
        {
            SourceBridge = _options.SourceBridge,
            Currency = UsdtAsset,
            Network = _options.UsdtNetwork,
            Amount = _options.UsdtExtractionAmount,
            ToAddress = destinationAddress,
            ApprovedExecution = true,
            Signers = _options.AuthorizedSigners
        };

        var payloadJson = JsonSerializer.Serialize(payoutRequest, JsonOptions);
        var url = BuildUrl(_options.LiquidityBridgePayoutPath);
        var attempt = 0;

        while (true)
        {
            attempt++;
            cancellationToken.ThrowIfCancellationRequested();

            try
            {
                using var request = BuildWriteRequest(HttpMethod.Post, url, payloadJson, jwt, lickHeaderValue, correlationId);
                using var response = await _httpClient.SendAsync(request, cancellationToken);
                var body = await response.Content.ReadAsStringAsync(cancellationToken);

                if (response.StatusCode == HttpStatusCode.Unauthorized)
                {
                    var errorCode = TryReadErrorCode(body) ?? "LICK_REQUIRED";
                    throw new LickExtractionAuthorizationException(
                        "Liquidity bridge payout rejected: JWT and/or LICK envelope required.",
                        errorCode);
                }

                if (IsNonRetryableClientError(response.StatusCode))
                {
                    var error = TryReadErrorMessage(body) ?? $"HTTP {(int)response.StatusCode}";
                    return new LiquidityBridgeCryptoTransferResponse { Success = false, Error = error };
                }

                if (!response.IsSuccessStatusCode)
                {
                    if (attempt >= _options.MaxRetryAttempts || !IsTransientStatusCode(response.StatusCode))
                        return new LiquidityBridgeCryptoTransferResponse
                        {
                            Success = false,
                            Error = $"Liquidity bridge payout failed with HTTP {(int)response.StatusCode}."
                        };

                    await DelayBeforeRetryAsync(attempt, cancellationToken);
                    continue;
                }

                return JsonSerializer.Deserialize<LiquidityBridgeCryptoTransferResponse>(body, JsonOptions)
                       ?? new LiquidityBridgeCryptoTransferResponse { Success = false, Error = "Empty payout response body." };
            }
            catch (LickExtractionClientException)
            {
                throw;
            }
            catch (Exception ex) when (IsTransientException(ex) && attempt < _options.MaxRetryAttempts)
            {
                _logger.LogWarning(
                    ex,
                    "Transient failure during liquidity bridge payout POST. CorrelationId={CorrelationId} Attempt={Attempt}",
                    correlationId,
                    attempt);
                await DelayBeforeRetryAsync(attempt, cancellationToken);
            }
        }
    }

    private async Task<LickExtractionResponse> PostExtractionWithRetryAsync(
        string payloadJson,
        string jwt,
        string lickHeaderValue,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var url = BuildUrl(_options.ExtractionPath);
        var attempt = 0;

        while (true)
        {
            attempt++;
            cancellationToken.ThrowIfCancellationRequested();

            try
            {
                using var request = BuildWriteRequest(HttpMethod.Post, url, payloadJson, jwt, lickHeaderValue, correlationId);
                using var response = await _httpClient.SendAsync(request, cancellationToken);
                var body = await response.Content.ReadAsStringAsync(cancellationToken);

                if (response.StatusCode == HttpStatusCode.Unauthorized)
                {
                    var errorCode = TryReadErrorCode(body) ?? "LICK_REQUIRED";
                    throw new LickExtractionAuthorizationException(
                        "LICK extraction rejected: JWT and/or LICK envelope required.",
                        errorCode);
                }

                if (IsNonRetryableClientError(response.StatusCode))
                {
                    throw new LickExtractionPolicyException(
                        $"LICK extraction rejected with HTTP {(int)response.StatusCode}.",
                        (int)response.StatusCode);
                }

                if (!response.IsSuccessStatusCode)
                {
                    if (attempt >= _options.MaxRetryAttempts || !IsTransientStatusCode(response.StatusCode))
                        throw new LickExtractionClientException(
                            $"LICK extraction failed with HTTP {(int)response.StatusCode}.");

                    await DelayBeforeRetryAsync(attempt, cancellationToken);
                    continue;
                }

                return JsonSerializer.Deserialize<LickExtractionResponse>(body, JsonOptions)
                       ?? throw new LickExtractionClientException("Empty LICK extraction response body.");
            }
            catch (LickExtractionClientException)
            {
                throw;
            }
            catch (Exception ex) when (IsTransientException(ex) && attempt < _options.MaxRetryAttempts)
            {
                _logger.LogWarning(
                    ex,
                    "Transient failure during LICK extraction POST. CorrelationId={CorrelationId} Attempt={Attempt}",
                    correlationId,
                    attempt);
                await DelayBeforeRetryAsync(attempt, cancellationToken);
            }
        }
    }

    private async Task<TransferStatusResponse> GetTransferStatusAsync(
        string trackingId,
        string jwt,
        string lickHeaderValue,
        string correlationId,
        CancellationToken cancellationToken)
    {
        var path = string.Format(CultureInfo.InvariantCulture, _options.StatusPathTemplate, Uri.EscapeDataString(trackingId));
        var url = BuildUrl(path);
        var attempt = 0;

        while (true)
        {
            attempt++;
            cancellationToken.ThrowIfCancellationRequested();

            try
            {
                using var request = BuildWriteRequest(HttpMethod.Get, url, bodyJson: null, jwt, lickHeaderValue, correlationId);
                using var response = await _httpClient.SendAsync(request, cancellationToken);
                var body = await response.Content.ReadAsStringAsync(cancellationToken);

                if (response.StatusCode == HttpStatusCode.Unauthorized)
                {
                    var errorCode = TryReadErrorCode(body) ?? "LICK_REQUIRED";
                    throw new LickExtractionAuthorizationException(
                        "Transfer status query rejected: JWT and/or LICK envelope required.",
                        errorCode);
                }

                if (IsNonRetryableClientError(response.StatusCode))
                {
                    throw new LickExtractionPolicyException(
                        $"Transfer status query rejected with HTTP {(int)response.StatusCode}.",
                        (int)response.StatusCode);
                }

                if (!response.IsSuccessStatusCode)
                {
                    if (attempt >= _options.MaxRetryAttempts || !IsTransientStatusCode(response.StatusCode))
                        throw new LickExtractionClientException(
                            $"Transfer status query failed with HTTP {(int)response.StatusCode}.");

                    await DelayBeforeRetryAsync(attempt, cancellationToken);
                    continue;
                }

                return JsonSerializer.Deserialize<TransferStatusResponse>(body, JsonOptions)
                       ?? throw new LickExtractionClientException("Empty transfer status response body.");
            }
            catch (LickExtractionClientException)
            {
                throw;
            }
            catch (Exception ex) when (IsTransientException(ex) && attempt < _options.MaxRetryAttempts)
            {
                _logger.LogWarning(
                    ex,
                    "Transient failure during transfer status GET. CorrelationId={CorrelationId} TrackingId={TrackingId} Attempt={Attempt}",
                    correlationId,
                    trackingId,
                    attempt);
                await DelayBeforeRetryAsync(attempt, cancellationToken);
            }
        }
    }

    private HttpRequestMessage BuildWriteRequest(
        HttpMethod method,
        Uri url,
        string? bodyJson,
        string jwt,
        string lickHeaderValue,
        string correlationId)
    {
        var request = new HttpRequestMessage(method, url);
        request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", jwt);
        request.Headers.TryAddWithoutValidation("X-LICK", lickHeaderValue);
        request.Headers.TryAddWithoutValidation("X-Correlation-Id", correlationId);
        request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));

        if (!string.IsNullOrEmpty(bodyJson))
            request.Content = new StringContent(bodyJson, Encoding.UTF8, "application/json");

        return request;
    }

    private Uri BuildUrl(string path)
    {
        var baseUri = _options.BaseUrl.TrimEnd('/');
        var normalizedPath = path.StartsWith('/') ? path : $"/{path}";
        return new Uri($"{baseUri}{normalizedPath}", UriKind.Absolute);
    }

    private async Task DelayBeforeRetryAsync(int attempt, CancellationToken cancellationToken)
    {
        var delayMs = _options.RetryDelayMilliseconds * attempt;
        await Task.Delay(delayMs, cancellationToken);
    }

    private static bool IsTransientException(Exception ex) =>
        ex is HttpRequestException or TaskCanceledException;

    private static bool IsTransientStatusCode(HttpStatusCode statusCode) =>
        statusCode is HttpStatusCode.RequestTimeout
            or HttpStatusCode.TooManyRequests
            or HttpStatusCode.InternalServerError
            or HttpStatusCode.BadGateway
            or HttpStatusCode.ServiceUnavailable
            or HttpStatusCode.GatewayTimeout;

    private static bool IsNonRetryableClientError(HttpStatusCode statusCode) =>
        (int)statusCode is >= 400 and < 500
        && statusCode != HttpStatusCode.RequestTimeout
        && statusCode != HttpStatusCode.TooManyRequests;

    private static string? TryReadErrorMessage(string body)
    {
        try
        {
            using var doc = JsonDocument.Parse(body);
            if (doc.RootElement.TryGetProperty("error", out var error))
                return error.GetString();
        }
        catch (JsonException)
        {
            // Ignore malformed error payloads.
        }

        return null;
    }

    private static string? TryReadErrorCode(string body)
    {
        try
        {
            using var doc = JsonDocument.Parse(body);
            if (doc.RootElement.TryGetProperty("errorCode", out var code))
                return code.GetString();
            if (doc.RootElement.TryGetProperty("code", out var altCode))
                return altCode.GetString();
        }
        catch (JsonException)
        {
            // Ignore malformed error payloads.
        }

        return null;
    }

    private static string ComputeSha256Hex(string canonicalJson)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(canonicalJson));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }

    private static string GenerateUetrSubject() =>
        $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{Guid.NewGuid():N}"[..40];

    private string FormatAmount(decimal amount) =>
        amount.ToString($"F{_options.UsdtDecimals}", CultureInfo.InvariantCulture);

    internal static string MaskIdentifier(string value)
    {
        if (string.IsNullOrWhiteSpace(value))
            return "***";

        var trimmed = value.Trim();
        if (trimmed.Length <= 8)
            return $"{trimmed[..2]}***";

        return $"{trimmed[..4]}***{trimmed[^4..]}";
    }
}
