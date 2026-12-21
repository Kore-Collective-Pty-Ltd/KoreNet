using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Real proof-of-reserves signal for the PNR go-live status surface. Reads the
/// on-chain ReserveAttestationRegistry on KoreChain (attestationCount +
/// totalActiveValueUsd6) over JSON-RPC. FAIL-CLOSED: any unreachable RPC,
/// malformed response or zero active attestations reports ProofAttached=false.
/// </summary>
public interface IPnrOracleProofSource
{
    Task<PnrOracleProofStatus> GetStatusAsync(CancellationToken ct = default);
}

public sealed record PnrOracleProofStatus(bool ProofAttached, string Detail);

public sealed class KoreChainReserveAttestationProofSource : IPnrOracleProofSource
{
    // eth_call selectors (keccak256, precomputed — ReserveAttestationRegistry ABI)
    private const string SelAttestationCount = "0xa15b9321";   // attestationCount()
    private const string SelTotalActiveValue = "0xa41a1e66";   // totalActiveValueUsd6()

    private static readonly string DefaultRegistry = "0x05c632E2693038B8f2D659E0FFb4547717dAC8bD";

    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreChainReserveAttestationProofSource> _logger;
    private readonly string _rpcUrl;
    private readonly string _registryAddress;

    public KoreChainReserveAttestationProofSource(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<KoreChainReserveAttestationProofSource> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
        _rpcUrl = configuration["PnrControlPlane:OracleProof:RpcUrl"]
            ?? Environment.GetEnvironmentVariable("PNR_ORACLE_PROOF_RPC_URL")
            ?? "http://korechain-rpc.korechain-mainnet.svc.cluster.local:8545";
        _registryAddress = configuration["PnrControlPlane:OracleProof:RegistryAddress"]
            ?? Environment.GetEnvironmentVariable("PNR_ORACLE_PROOF_REGISTRY")
            ?? DefaultRegistry;
    }

    public async Task<PnrOracleProofStatus> GetStatusAsync(CancellationToken ct = default)
    {
        try
        {
            var countResult = await EthCallAsync(SelAttestationCount, ct);
            var totalResult = await EthCallAsync(SelTotalActiveValue, ct);

            if (countResult is null || totalResult is null)
            {
                return new PnrOracleProofStatus(false, "reserve attestation registry unreachable or malformed");
            }

            var count = HexToLong(countResult);
            var totalActive = HexToBigInteger(totalResult);
            var attached = count > 0 && totalActive > 0;

            return new PnrOracleProofStatus(
                attached,
                $"registry={_registryAddress} attestations={count} totalActiveUsd6={totalActive}");
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Oracle proof-of-reserves check failed");
            return new PnrOracleProofStatus(false, $"proof check error: {ex.Message}");
        }
    }

    private async Task<string?> EthCallAsync(string data, CancellationToken ct)
    {
        var payload = new
        {
            jsonrpc = "2.0",
            id = 1,
            method = "eth_call",
            @params = new object[]
            {
                new { to = _registryAddress, data },
                "latest"
            }
        };

        using var response = await _httpClient.PostAsJsonAsync(_rpcUrl, payload, ct);
        response.EnsureSuccessStatusCode();

        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
        var root = doc.RootElement;
        if (root.TryGetProperty("error", out _))
        {
            return null;
        }
        if (!root.TryGetProperty("result", out var result) || result.ValueKind != JsonValueKind.String)
        {
            return null;
        }

        var hex = result.GetString();
        return string.IsNullOrWhiteSpace(hex) || hex == "0x" ? null : hex;
    }

    private static long HexToLong(string hex)
    {
        var trimmed = hex.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? hex[2..] : hex;
        return long.TryParse(trimmed, System.Globalization.NumberStyles.HexNumber, null, out var value)
            ? value
            : 0;
    }

    // uint256 values (e.g. totalActiveValueUsd6 = 99Q) exceed Int64 — parse as BigInteger.
    private static System.Numerics.BigInteger HexToBigInteger(string hex)
    {
        var trimmed = hex.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? hex[2..] : hex;
        try
        {
            return System.Numerics.BigInteger.Parse(
                trimmed,
                System.Globalization.NumberStyles.HexNumber,
                System.Globalization.CultureInfo.InvariantCulture);
        }
        catch (Exception)
        {
            return System.Numerics.BigInteger.Zero;
        }
    }
}
