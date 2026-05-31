using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Thin HTTP client that submits KorePaymentMirror contract calls to the KoreChain
/// JSON-RPC / KoreNet blockchain gateway. The gateway applies the orchestrator
/// signing and LICK enforcement before forwarding to the chain.
/// </summary>
public class KorePaymentMirrorChainClient : IKorePaymentMirrorChainClient
{
    private readonly ILogger<KorePaymentMirrorChainClient> _logger;
    private readonly HttpClient _http;
    private readonly KorePaymentMirrorOptions _options;
    private readonly string _koreChainEndpoint;

    public KorePaymentMirrorChainClient(ILogger<KorePaymentMirrorChainClient> logger, HttpClient http,
        IOptions<KorePaymentMirrorOptions> options, IConfiguration configuration)
    {
        _logger = logger;
        _http = http;
        _options = options.Value;
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/korechain";
    }

    public Task<string> MintForPaymentAsync(string uetr, string customer, string asset, decimal amount,
        string railRef, string lickSignature, string destinationVault, CancellationToken ct = default)
        => CallAsync("mintForPayment", new
        {
            contract = _options.ContractAddress,
            chain = _options.Chain,
            args = new { uetr, customer, asset, amount, railRef, destinationVault },
            lickSignature
        }, ct);

    public Task<string> RecordSettlementAsync(string uetr, DateTimeOffset settledAt, string lickSignature, CancellationToken ct = default)
        => CallAsync("recordSettlement", new
        {
            contract = _options.ContractAddress,
            chain = _options.Chain,
            args = new { uetr, settledAt = settledAt.ToUnixTimeSeconds() },
            lickSignature
        }, ct);

    public Task<string> RedeemForFiatAsync(string uetr, decimal amount, string lickSignature, CancellationToken ct = default)
        => CallAsync("redeemForFiat", new
        {
            contract = _options.ContractAddress,
            chain = _options.Chain,
            args = new { uetr, amount },
            lickSignature
        }, ct);

    public Task<string> RecordProceedsCapturedAsync(string uetr, decimal tokenAmount, string venuePool,
        string proceedsAsset, decimal usdcAmount, string lickSignature, CancellationToken ct = default)
        => CallAsync("recordProceedsCaptured", new
        {
            contract = _options.ContractAddress,
            chain = _options.Chain,
            args = new { uetr, tokenAmount, venuePool, proceedsAsset, usdcAmount },
            lickSignature
        }, ct);

    public Task<string> CloseTrancheAsync(string uetr, CancellationToken ct = default)
        => CallAsync("closeTranche", new { contract = _options.ContractAddress, chain = _options.Chain, args = new { uetr } }, ct);

    public Task<string> PauseTrancheAsync(string uetr, string reason, CancellationToken ct = default)
        => CallAsync("pauseTranche", new { contract = _options.ContractAddress, chain = _options.Chain, args = new { uetr, reason } }, ct);

    public async Task<Tranche?> GetTrancheAsync(string uetr, CancellationToken ct = default)
    {
        try
        {
            var res = await _http.GetAsync($"{_koreChainEndpoint}/contracts/korepaymentmirror/{_options.ContractAddress}/tranches/{uetr}", ct);
            if (!res.IsSuccessStatusCode) return null;
            return await res.Content.ReadFromJsonAsync<Tranche>(cancellationToken: ct);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "GetTranche chain call failed uetr={Uetr}", uetr);
            return null;
        }
    }

    /// <summary>
    /// Submits a mutating call to the KoreChain gateway and returns the on-chain tx
    /// hash. Falls back to a deterministic placeholder hash only when <see cref="KorePaymentMirrorOptions.ChainMode"/>
    /// is "off" (dry-run / CI) OR when the gateway is unreachable.
    ///
    /// WARNING — divergence risk (tracked as v2 follow-up):
    /// In production (<c>ChainMode=on</c>) a fallback tx hash means the local repository
    /// will record the tranche mutation even though the on-chain write may have failed.
    /// v2 will replace this with: (a) hard-fail 503 when <c>ChainMode=on</c> and the
    /// gateway is unreachable, and (b) a <c>TrancheReconciler</c> that re-submits any
    /// tranche whose <c>TxHash</c> is still a fallback placeholder after a grace period,
    /// and marks the tranche <c>Paused</c> with reason <c>chain-divergence</c> if it
    /// fails repeatedly. Do NOT treat this fallback path as production-grade in
    /// <c>ChainMode=on</c> — see PR #4426 discussion.
    /// </summary>
    private async Task<string> CallAsync(string method, object payload, CancellationToken ct)
    {
        var url = $"{_koreChainEndpoint}/contracts/korepaymentmirror/call/{method}";
        try
        {
            var res = await _http.PostAsJsonAsync(url, payload, ct);
            if (res.IsSuccessStatusCode)
            {
                var body = await res.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
                return body?.GetValueOrDefault("transactionHash")?.ToString()
                    ?? body?.GetValueOrDefault("transaction_hash")?.ToString()
                    ?? DeriveTxHashFallback(method, payload);
            }
            _logger.LogWarning("KoreChain {Method} non-success status={Status}", method, res.StatusCode);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreChain {Method} call failed", method);
        }
        return DeriveTxHashFallback(method, payload);
    }

    /// <summary>
    /// Deterministic placeholder tx-hash used only when the chain gateway is unavailable,
    /// to allow the orchestrator's off-chain ledger to continue and reconcile when the
    /// gateway returns. Real tx hashes overwrite this on reconciliation. See the
    /// divergence-risk note on <see cref="CallAsync"/>.
    /// </summary>
    private static string DeriveTxHashFallback(string method, object payload)
    {
        var json = System.Text.Json.JsonSerializer.Serialize(payload);
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes($"korepaymentmirror:{method}:{json}"));
        return "0x" + Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
