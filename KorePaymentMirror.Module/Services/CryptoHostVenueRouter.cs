using System.Net.Http.Json;
using KorePaymentMirror.Module.Config;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Routes burn-via-sell operations through the configured venue priority:
///   CryptoHost private pool → KoreExchange → private Uniswap v2 pair.
/// The OKX off-ramp is brokered via BENJIIP as an off-chain workflow and is not
/// directly invoked from this router in v1 (enabled in v2 via BENJIIP webhook).
/// </summary>
public class CryptoHostVenueRouter : ICryptoHostVenueRouter
{
    private readonly ILogger<CryptoHostVenueRouter> _logger;
    private readonly HttpClient _http;
    private readonly CryptoHostOptions _options;

    public CryptoHostVenueRouter(ILogger<CryptoHostVenueRouter> logger, HttpClient http, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.CryptoHost;
        if (_http.BaseAddress is null && !string.IsNullOrEmpty(_options.BaseUrl))
        {
            _http.BaseAddress = new Uri(_options.BaseUrl.TrimEnd('/') + "/");
        }
    }

    public async Task<VenueSellResult> SellMirrorTokensAsync(string uetr, decimal tokenAmount, string preferredVenue, CancellationToken ct = default)
    {
        var venues = OrderVenues(preferredVenue);
        Exception? lastError = null;
        foreach (var venue in venues)
        {
            try
            {
                var payload = new { uetr, tokenAmount, venue };
                var res = await _http.PostAsJsonAsync("api/v1/cryptohost/venue/sell-mirror-tokens", payload, ct);
                if (res.IsSuccessStatusCode)
                {
                    var body = await res.Content.ReadFromJsonAsync<VenueSellResponse>(cancellationToken: ct);
                    if (body is not null)
                    {
                        return new VenueSellResult(body.Venue, body.VenuePoolAddress, body.ProceedsAsset, body.UsdcAmount, body.VenueTxRef);
                    }
                }
                _logger.LogWarning("CryptoHost venue={Venue} non-success status={Status}", venue, res.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "CryptoHost venue={Venue} call failed", venue);
                lastError = ex;
            }
        }
        throw new InvalidOperationException(
            $"CryptoHost venue router exhausted all venues for uetr={uetr}", lastError);
    }

    private List<string> OrderVenues(string preferredVenue)
    {
        var ordered = new List<string>();
        if (!string.IsNullOrEmpty(preferredVenue)) ordered.Add(preferredVenue);
        foreach (var v in _options.VenuePriority)
        {
            if (!ordered.Contains(v, StringComparer.OrdinalIgnoreCase)) ordered.Add(v);
        }
        return ordered;
    }

    private record VenueSellResponse(string Venue, string VenuePoolAddress, string ProceedsAsset, decimal UsdcAmount, string? VenueTxRef);
}
