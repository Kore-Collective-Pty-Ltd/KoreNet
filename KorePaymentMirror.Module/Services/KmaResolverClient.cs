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
///
/// Fail-closed semantics: any KMA failure (network error, non-success status, malformed
/// payload) raises <see cref="KmaResolutionException"/>. The previous implementation
/// returned a SHA256-derived fallback address on failure, which would have minted mirror
/// tokens to an EVM address whose private key no party holds — permanently irrecoverable
/// funds. Aborting the mint is the only safe behaviour.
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

        HttpResponseMessage res;
        try
        {
            res = await _http.PostAsJsonAsync("api/v1/kma/resolve-mirror-recipient", payload, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            // Only pass through *caller-initiated* cooperative cancellation. Without the
            // `when` guard, this catch also swallows HttpClient's internal-timeout
            // TaskCanceledException (a subclass of OperationCanceledException) — that
            // would bypass the KmaResolutionException wrap on line below, skip the
            // KorePaymentMirror.MintAborted.KmaResolutionFailed audit entry + event,
            // and surface as an unhandled 500 from the mint endpoint. With the guard,
            // HTTP-timeout TaskCanceledException falls through to the generic Exception
            // catch and is still fail-closed via KmaResolutionException (Devin Review
            // #4428 BUG-0001).
            throw;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KMA resolve-mirror-recipient transport failure for koreId={KoreId}", customerKoreId);
            throw new KmaResolutionException(customerKoreId, destinationBankAccount,
                $"KMA resolver unreachable: {ex.Message}", ex);
        }

        // `using` ensures the response (and its socket / connection-pool lease) is
        // disposed on every exit path, including all of the throw-branches below.
        // Prior code only disposed on the happy path, leaking connections on error.
        using (res)
        {
            if (!res.IsSuccessStatusCode)
            {
                _logger.LogError("KMA resolve-mirror-recipient non-success status={Status} for koreId={KoreId}", res.StatusCode, customerKoreId);
                throw new KmaResolutionException(customerKoreId, destinationBankAccount,
                    $"KMA resolver returned non-success status {(int)res.StatusCode} ({res.StatusCode})");
            }

            KmaResolveResponse? body;
            try
            {
                body = await res.Content.ReadFromJsonAsync<KmaResolveResponse>(cancellationToken: ct);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                // Same precision as the outer catch: only caller-initiated cancellation
                // propagates; any internal-timeout TaskCanceledException from
                // ReadFromJsonAsync still fails-closed through the generic catch below.
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KMA resolve-mirror-recipient malformed payload for koreId={KoreId}", customerKoreId);
                throw new KmaResolutionException(customerKoreId, destinationBankAccount,
                    $"KMA resolver returned malformed payload: {ex.Message}", ex);
            }

            if (body is null || string.IsNullOrWhiteSpace(body.OnChainRecipient))
            {
                throw new KmaResolutionException(customerKoreId, destinationBankAccount,
                    "KMA resolver returned empty or null on-chain recipient");
            }

            return new KmaResolutionResult(
                customerKoreId,
                body.OnChainRecipient,
                body.VaultPairedWallet,
                body.KmaDefaultWallet,
                body.VaultPaired);
        }
    }

    private record KmaResolveResponse(string OnChainRecipient, string? VaultPairedWallet, string KmaDefaultWallet, bool VaultPaired);
}
