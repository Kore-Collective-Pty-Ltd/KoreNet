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
    private readonly IConfiguration _configuration;
    private readonly string _koreChainEndpoint;

    public KorePaymentMirrorChainClient(ILogger<KorePaymentMirrorChainClient> logger, HttpClient http,
        IOptions<KorePaymentMirrorOptions> options, IConfiguration configuration)
    {
        _logger = logger;
        _http = http;
        _options = options.Value;
        _configuration = configuration;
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
    /// hash. On gateway failure the outcome is truthful:
    ///
    /// - When chain writes are NOT explicitly disabled for a non-production
    ///   environment (<c>KorePaymentMirror:ChainMode</c> / <c>KoreChain:Mode</c> =
    ///   off|dry-run|test|simulation|disabled, and DOTNET/ASPNETCORE_ENVIRONMENT is
    ///   not Production), a clearly-marked non-authoritative placeholder
    ///   (<c>SIMULATED-PLACEHOLDER-*</c>) is returned so off-chain test flows can
    ///   continue. It is NOT a transaction hash and must never be reconciled as one.
    /// - In every other case — including ALL production configurations — the call
    ///   fails closed with <see cref="InvalidOperationException"/> and NO fake tx
    ///   hash is returned or persisted.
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
                var txHash = body?.GetValueOrDefault("transactionHash")?.ToString()
                    ?? body?.GetValueOrDefault("transaction_hash")?.ToString();
                if (!string.IsNullOrWhiteSpace(txHash))
                {
                    return txHash;
                }
                _logger.LogWarning("KoreChain {Method} returned success without a transactionHash", method);
            }
            else
            {
                _logger.LogWarning("KoreChain {Method} non-success status={Status}", method, res.StatusCode);
            }
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreChain {Method} call failed", method);
        }

        if (PlaceholderHashesPermitted())
        {
            _logger.LogWarning(
                "KoreChain {Method} unavailable; returning marked non-authoritative placeholder (test mode only)", method);
            return DeriveTxHashFallback(method, payload);
        }

        throw new InvalidOperationException(
            $"KoreChain {method} failed and placeholder tx-hashes are not permitted in this configuration " +
            "(fail-closed: no synthetic transaction hash will be persisted). " +
            "Set KorePaymentMirror:ChainMode=off in a non-production environment to enable test placeholders.");
    }

    /// <summary>
    /// Placeholder tx-hash permitted ONLY when chain writes are explicitly disabled
    /// AND the host environment is not Production. The returned value is prefixed
    /// <c>SIMULATED-PLACEHOLDER-</c> so it can never be mistaken for a canonical
    /// transaction hash downstream.
    /// </summary>
    private bool PlaceholderHashesPermitted()
    {
        var mode = (_configuration["KorePaymentMirror:ChainMode"]
            ?? _configuration["KoreChain:Mode"]
            ?? Environment.GetEnvironmentVariable("KOREPAYMENTMIRROR_CHAINMODE")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_MODE")
            ?? "on").Trim();

        var disabled = mode.Equals("off", StringComparison.OrdinalIgnoreCase)
            || mode.Equals("dry-run", StringComparison.OrdinalIgnoreCase)
            || mode.Equals("dryrun", StringComparison.OrdinalIgnoreCase)
            || mode.Equals("test", StringComparison.OrdinalIgnoreCase)
            || mode.Equals("simulation", StringComparison.OrdinalIgnoreCase)
            || mode.Equals("disabled", StringComparison.OrdinalIgnoreCase);
        if (!disabled)
        {
            return false;
        }

        var env = (_configuration["DOTNET_ENVIRONMENT"]
            ?? Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT")
            ?? _configuration["ASPNETCORE_ENVIRONMENT"]
            ?? Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")
            ?? string.Empty).Trim();

        // Non-authoritative placeholders can never run under a production config.
        return !env.Equals("Production", StringComparison.OrdinalIgnoreCase)
            && !env.Equals("Prod", StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Deterministic NON-AUTHORITATIVE placeholder returned only when
    /// <see cref="PlaceholderHashesPermitted"/> is true (explicit chain-mode off in a
    /// non-production environment). The <c>SIMULATED-PLACEHOLDER-</c> prefix marks it
    /// as never-a-real-transaction-hash; it is not hex and not 0x-prefixed so it
    /// cannot pass downstream hash validation.
    /// </summary>
    private static string DeriveTxHashFallback(string method, object payload)
    {
        var json = System.Text.Json.JsonSerializer.Serialize(payload);
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes($"korepaymentmirror:{method}:{json}"));
        return "SIMULATED-PLACEHOLDER-" + Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
