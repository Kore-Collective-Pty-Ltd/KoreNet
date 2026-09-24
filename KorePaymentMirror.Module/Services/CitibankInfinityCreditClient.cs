using System.Net.Http.Json;
using KorePaymentMirror.Module.Config;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Draws against the Citibank Infinity credit-line to bridge tombstone gaps when the
/// customer redeems fiat before real funds have arrived at the destination bank.
/// Backed by existing infrastructure in <c>KORS.GoLive.Module</c> (LedgerRemediationService).
/// </summary>
public class CitibankInfinityCreditClient : ICitibankInfinityCreditClient
{
    private readonly ILogger<CitibankInfinityCreditClient> _logger;
    private readonly HttpClient _http;
    private readonly CitibankInfinityCreditLineOptions _options;
    private readonly string _korsEndpoint;

    public CitibankInfinityCreditClient(ILogger<CitibankInfinityCreditClient> logger, HttpClient http,
        IOptions<KorePaymentMirrorOptions> root, IConfiguration configuration)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.CitibankInfinityCreditLine;
        _korsEndpoint = configuration["KORS:GoLiveEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORS_GOLIVE_ENDPOINT")
            ?? "http://kors-golive-module/";
    }

    public async Task<InfinityCreditDrawResult> DrawAsync(string uetr, decimal amountUsd, string reason, string lickSignature, CancellationToken ct = default)
    {
        if (!_options.Enabled)
        {
            return new InfinityCreditDrawResult($"infinity-disabled:{uetr}", 0m, 0m, "Disabled");
        }
        var payload = new
        {
            uetr,
            amountUsd,
            reason,
            accountId = _options.AccountId,
            lickSignature,
            source = "korenet.paymentmirror"
        };
        try
        {
            var res = await _http.PostAsJsonAsync($"{_korsEndpoint.TrimEnd('/')}/api/v1/kors/infinity-credit/draw", payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<InfinityDrawResponse>(cancellationToken: ct);
                if (body is not null)
                {
                    return new InfinityCreditDrawResult(body.DrawId, body.AmountUsd, body.RemainingHeadroom, body.Status);
                }
            }
            _logger.LogWarning("CitiInfinity draw non-success status={Status}", res.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CitiInfinity draw failed");
        }
        return new InfinityCreditDrawResult($"infinity-queued:{uetr}:{Guid.NewGuid():N}", amountUsd, 0m, "Queued");
    }

    public async Task<decimal> GetAvailableHeadroomAsync(CancellationToken ct = default)
    {
        if (!_options.Enabled) return 0m;
        try
        {
            var res = await _http.GetAsync($"{_korsEndpoint.TrimEnd('/')}/api/v1/kors/infinity-credit/headroom?accountId={_options.AccountId}", ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<HeadroomResponse>(cancellationToken: ct);
                return body?.RemainingHeadroom ?? _options.MaxDrawUsd;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CitiInfinity headroom lookup failed; returning configured max");
        }
        return _options.MaxDrawUsd;
    }

    private record InfinityDrawResponse(string DrawId, decimal AmountUsd, decimal RemainingHeadroom, string Status);
    private record HeadroomResponse(decimal RemainingHeadroom);
}

public class MasterWalletReceiptClient : IMasterWalletReceiptClient
{
    private readonly ILogger<MasterWalletReceiptClient> _logger;
    private readonly HttpClient _http;
    private readonly KorePaymentMirrorOptions _options;
    private readonly string _koreChainEndpoint;

    public MasterWalletReceiptClient(ILogger<MasterWalletReceiptClient> logger, HttpClient http,
        IOptions<KorePaymentMirrorOptions> options, IConfiguration configuration)
    {
        _logger = logger;
        _http = http;
        _options = options.Value;
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/korechain";
    }

    public async Task<string> MintReceiptAsync(string uetr, string recipient, string metadataJson, string lickSignature, CancellationToken ct = default)
    {
        var payload = new
        {
            contract = _options.MasterWalletReceiptAddress,
            chain = _options.Chain,
            args = new { to = recipient, metadataJson, uetr },
            lickSignature
        };
        try
        {
            var res = await _http.PostAsJsonAsync($"{_koreChainEndpoint}/contracts/masterwallet/mintWithMetadata", payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                return body?.GetValueOrDefault("tokenId")?.ToString()
                    ?? body?.GetValueOrDefault("token_id")?.ToString()
                    ?? $"receipt-queued:{uetr}";
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "MasterWallet receipt mint failed");
        }
        return $"receipt-queued:{uetr}";
    }
}
