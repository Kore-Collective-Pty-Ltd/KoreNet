using System.Net.Http.Json;
using KorePaymentMirror.Module.Config;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Thin client over the existing <c>FlashLoan.Module</c>. Opens TTL-bounded bridges
/// to cover tombstone gaps between the time a customer redeems fiat and the time
/// real fiat arrives at the destination bank.
/// </summary>
public class FlashLoanClient : IFlashLoanClient
{
    private readonly ILogger<FlashLoanClient> _logger;
    private readonly HttpClient _http;
    private readonly FlashLoanOptions _options;

    public FlashLoanClient(ILogger<FlashLoanClient> logger, HttpClient http, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.FlashLoan;
        if (_http.BaseAddress is null && !string.IsNullOrEmpty(_options.BaseUrl))
        {
            _http.BaseAddress = new Uri(_options.BaseUrl.TrimEnd('/') + "/");
        }
    }

    public async Task<FlashBridgeResult> OpenBridgeAsync(string uetr, decimal amount, string asset, int ttlSeconds, string lickSignature, CancellationToken ct = default)
    {
        var payload = new
        {
            uetr,
            amount,
            asset,
            ttlSeconds = ttlSeconds > 0 ? ttlSeconds : _options.DefaultTtlSeconds,
            lickSignature,
            purpose = "korenet.paymentmirror.tombstone-gap-bridge"
        };
        try
        {
            var res = await _http.PostAsJsonAsync("api/v1/flashloan/open-bridge", payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<FlashBridgeResponse>(cancellationToken: ct);
                if (body is not null)
                {
                    return new FlashBridgeResult(body.BridgeId, body.Status, body.Amount, body.TtlSeconds, body.ExpiresAt);
                }
            }
            _logger.LogWarning("FlashLoan open-bridge non-success status={Status}", res.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "FlashLoan open-bridge failed");
        }
        var queuedId = $"bridge-queued:{uetr}:{Guid.NewGuid():N}";
        return new FlashBridgeResult(queuedId, "Queued", amount, ttlSeconds,
            DateTimeOffset.UtcNow.AddSeconds(ttlSeconds > 0 ? ttlSeconds : _options.DefaultTtlSeconds));
    }

    public async Task<bool> CloseBridgeAsync(string bridgeId, CancellationToken ct = default)
    {
        try
        {
            var res = await _http.PostAsJsonAsync($"api/v1/flashloan/close-bridge", new { bridgeId }, ct);
            return res.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "FlashLoan close-bridge failed id={BridgeId}", bridgeId);
            return false;
        }
    }

    private record FlashBridgeResponse(string BridgeId, string Status, decimal Amount, int TtlSeconds, DateTimeOffset ExpiresAt);
}

/// <summary>
/// Thin client over the existing <c>FlashMint.Module</c>. Used for peg-maintenance
/// arbitrage against the CryptoHost private pool — flash-mints mirror tokens within
/// a single transaction and must be repaid atomically.
/// </summary>
public class FlashMintClient : IFlashMintClient
{
    private readonly ILogger<FlashMintClient> _logger;
    private readonly HttpClient _http;
    private readonly FlashMintOptions _options;

    public FlashMintClient(ILogger<FlashMintClient> logger, HttpClient http, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.FlashMint;
        if (_http.BaseAddress is null && !string.IsNullOrEmpty(_options.BaseUrl))
        {
            _http.BaseAddress = new Uri(_options.BaseUrl.TrimEnd('/') + "/");
        }
    }

    public async Task<string> FlashMintAsync(string uetr, decimal amount, string callbackContract, string callbackData, string lickSignature, CancellationToken ct = default)
    {
        var payload = new
        {
            uetr,
            amount,
            callbackContract,
            callbackData,
            lickSignature,
            perBlockCapBps = _options.PerBlockCapBps,
            purpose = "korenet.paymentmirror.peg-maintenance"
        };
        try
        {
            var res = await _http.PostAsJsonAsync("api/v1/flashmint/execute", payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                return body?.GetValueOrDefault("transactionHash")?.ToString()
                    ?? body?.GetValueOrDefault("transaction_hash")?.ToString()
                    ?? $"flashmint-queued:{uetr}";
            }
            _logger.LogWarning("FlashMint execute non-success status={Status}", res.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "FlashMint execute failed");
        }
        return $"flashmint-queued:{uetr}";
    }
}
