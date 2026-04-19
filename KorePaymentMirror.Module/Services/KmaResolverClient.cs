using System.Net.Http.Json;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Calls the KMA.Module to resolve a destination bank account to an on-chain recipient.
/// Resolution order (per spec):
///   1. vault-paired wallet (from KMAAddressRegistryService)
///   2. customer's KMA default wallet (auto-provisioned on first resolve)
/// </summary>
public class KmaResolverClient : IKmaResolverClient
{
    private readonly ILogger<KmaResolverClient> _logger;
    private readonly HttpClient _http;
    private readonly KmaOptions _options;

    public KmaResolverClient(ILogger<KmaResolverClient> logger, HttpClient http, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _http = http;
        _options = root.Value.Kma;
        if (_http.BaseAddress is null && !string.IsNullOrEmpty(_options.BaseUrl))
        {
            _http.BaseAddress = new Uri(_options.BaseUrl.TrimEnd('/') + "/");
        }
    }

    public async Task<KmaResolutionResult> ResolveMirrorRecipientAsync(string customerKoreId, string destinationBankAccount, CancellationToken ct = default)
    {
        var payload = new
        {
            koreId = customerKoreId,
            destinationBankAccount,
            defaultWalletFallback = _options.DefaultWalletFallback
        };
        try
        {
            var res = await _http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<KmaResolveResponse>(cancellationToken: ct);
                if (body is not null)
                {
                    return new KmaResolutionResult(
                        customerKoreId,
                        body.OnChainRecipient,
                        body.VaultPairedWallet,
                        body.KmaDefaultWallet,
                        body.VaultPaired);
                }
            }
            _logger.LogWarning("KMA resolve-mirror-recipient non-success status={Status}; falling back to deterministic wallet", res.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KMA resolve-mirror-recipient failed; falling back to deterministic wallet");
        }

        var fallback = DeriveDeterministicWallet(customerKoreId);
        return new KmaResolutionResult(customerKoreId, fallback, null, fallback, false);
    }

    private static string DeriveDeterministicWallet(string koreId)
    {
        var bytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes($"kma-default:{koreId}"));
        return "0x" + Convert.ToHexString(bytes, 0, 20).ToLowerInvariant();
    }

    private record KmaResolveResponse(string OnChainRecipient, string? VaultPairedWallet, string KmaDefaultWallet, bool VaultPaired);
}
