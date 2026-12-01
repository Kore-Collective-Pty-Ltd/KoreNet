using System;
using System.Collections.Generic;
using System.Globalization;
using System.Net.Http;
using System.Numerics;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Auth;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Nethereum.Web3;

namespace KoreNet.API.Services;

public interface ICryptoWithdrawalReadinessService
{
    Task<CryptoWithdrawalReadinessResult> CheckAsync(CancellationToken cancellationToken = default);

    Task<CryptoWithdrawalReadinessResult> AssessAsync(
        double requiredKusdv2Whole,
        CancellationToken ct = default);
}

public sealed class CryptoWithdrawalReadinessResult
{
    public bool Ready { get; set; }
    public bool Healthy { get; set; }
    public IReadOnlyDictionary<string, string> Checks { get; set; } = new Dictionary<string, string>();
    public string? Blocker { get; set; }
}

/// <summary>
/// Health/readiness probes for crypto withdrawal surfaces and KoreChain corridor pre-flight checks.
/// </summary>
public sealed class CryptoWithdrawalReadinessService : ICryptoWithdrawalReadinessService
{
    private const string Erc20BalanceAbi =
        "[{\"constant\":true,\"inputs\":[{\"name\":\"_owner\",\"type\":\"address\"}],\"name\":\"balanceOf\",\"outputs\":[{\"name\":\"balance\",\"type\":\"uint256\"}],\"type\":\"function\"}]";

    private readonly IProductionOperationalGuard _guard;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IConfiguration _configuration;
    private readonly ILogger<CryptoWithdrawalReadinessService> _logger;
    private readonly FabricServiceTokenProvider _fabricTokens;

    public CryptoWithdrawalReadinessService(
        IProductionOperationalGuard guard,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<CryptoWithdrawalReadinessService> logger,
        FabricServiceTokenProvider fabricTokens)
    {
        _guard = guard;
        _httpClientFactory = httpClientFactory;
        _configuration = configuration;
        _logger = logger;
        _fabricTokens = fabricTokens;
    }

    public async Task<CryptoWithdrawalReadinessResult> CheckAsync(CancellationToken cancellationToken = default)
    {
        var result = await _guard.ReadinessAsync("CryptoWithdrawal", cancellationToken);
        var checks = new Dictionary<string, string>();
        var ready = false;
        var healthy = false;

        if (result is ObjectResult objectResult && objectResult.Value != null)
        {
            var payload = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, System.Text.Json.JsonElement>>(
                System.Text.Json.JsonSerializer.Serialize(objectResult.Value));
            if (payload != null)
            {
                ready = payload.TryGetValue("ready", out var readyEl) && readyEl.GetBoolean();
                healthy = payload.TryGetValue("healthy", out var healthyEl) && healthyEl.GetBoolean();
                if (payload.TryGetValue("checks", out var checksEl) && checksEl.ValueKind == System.Text.Json.JsonValueKind.Object)
                {
                    foreach (var prop in checksEl.EnumerateObject())
                    {
                        checks[prop.Name] = prop.Value.ToString();
                    }
                }
            }
        }
        else
        {
            checks["guard"] = "unexpected_response";
            return new CryptoWithdrawalReadinessResult { Ready = false, Healthy = false, Checks = checks };
        }

        var fabricBase = ResolveEnv("FABRIC_GRPC_URL", "Fabric:GrpcUrl")
            ?? "http://fabric-data.default.svc.cluster.local:8080";
        // The Fabric host enforces a deny-by-default JWT policy — the readiness
        // probe must authenticate with the read-only service identity or it
        // will always report http_401 and falsely mark the relay unhealthy.
        await ProbeHttpAsync(
            checks, "fabricCryptoRelay", fabricBase, "/api/blockchain/readiness",
            cancellationToken,
            authHeader: () => _fabricTokens.ReaderHeader());

        var bitcoinService = ResolveEnv("BITCOIN_SERVICE_URL") ?? "http://bitcoin-service.korenet.svc:80";
        await ProbeHttpAsync(checks, "bitcoinService", bitcoinService, "/health", cancellationToken, optional: true);

        var ethereumNode = ResolveEnv("ETHEREUM_NODE_URL") ?? "http://ethereum-node.korenet.svc:80";
        await ProbeHttpAsync(checks, "ethereumNode", ethereumNode, "/health", cancellationToken);

        var koreChain = ResolveEnv("KORECHAIN_ENDPOINT", "KoreChain:Endpoint", "KoreChain__Endpoint");
        if (!string.IsNullOrWhiteSpace(koreChain))
        {
            await ProbeHttpAsync(checks, "koreChainApi", koreChain, "/health", cancellationToken, optional: true);
        }

        foreach (var key in new[] { "fabricCryptoRelay", "ethereumNode" })
        {
            if (checks.TryGetValue(key, out var value)
                && (value.StartsWith("http_", StringComparison.Ordinal)
                    || value.StartsWith("unreachable:", StringComparison.Ordinal)
                    || value == "missing"))
            {
                ready = false;
                healthy = false;
            }
        }

        return new CryptoWithdrawalReadinessResult
        {
            Ready = ready,
            Healthy = healthy,
            Checks = checks
        };
    }

    public async Task<CryptoWithdrawalReadinessResult> AssessAsync(
        double requiredKusdv2Whole,
        CancellationToken ct = default)
    {
        var checks = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var requiredRaw = ToTokenUnits(requiredKusdv2Whole, 6);

        var koreSafe = _configuration["KoreChain:Bridge:KoreSafeAddress"];
        var deployerKey = ResolveSignerPrivateKey();
        var kusdv2 = _configuration["KoreChain:Bridge:KusdV2Contract"];
        var rpcUrl = _configuration["KoreChain:RpcUrl"] ?? "https://rpc.korenet.cloud";
        var lockMintBridge = _configuration["KoreChain:Bridge:LockMintBridge"];
        var ethTreasury = _configuration["Ethereum:TreasuryAddress"]
            ?? Environment.GetEnvironmentVariable("ETHEREUM_TREASURY_ADDRESS");

        // Fail closed: required corridor addresses must be explicitly configured. Never
        // probe against default/dev (Hardhat) addresses, which would falsely report readiness.
        if (string.IsNullOrWhiteSpace(koreSafe))
        {
            checks["koresafe_address"] = "NOT_CONFIGURED";
            return Blocked(checks, "KoreChain:Bridge:KoreSafeAddress not configured");
        }
        if (string.IsNullOrWhiteSpace(kusdv2))
        {
            checks["kusdv2_contract"] = "NOT_CONFIGURED";
            return Blocked(checks, "KoreChain:Bridge:KusdV2Contract not configured");
        }
        if (string.IsNullOrWhiteSpace(lockMintBridge))
        {
            checks["lockmint_bridge"] = "NOT_CONFIGURED";
            return Blocked(checks, "KoreChain:Bridge:LockMintBridge not configured");
        }
        if (string.IsNullOrWhiteSpace(ethTreasury))
        {
            checks["ethereum_treasury_address"] = "NOT_CONFIGURED";
            return Blocked(checks, "Ethereum:TreasuryAddress not configured");
        }

        if (string.IsNullOrWhiteSpace(deployerKey))
        {
            checks["signer_key"] = "MISSING";
            return Blocked(checks, "KoreChain signer private key not configured");
        }
        checks["signer_key"] = "CONFIGURED";

        var koreSafeKey = ResolveKoreSafePrivateKey();
        checks["koresafe_direct_sign"] = string.IsNullOrWhiteSpace(koreSafeKey) ? "UNAVAILABLE" : "AVAILABLE";
        checks["controller_relocate_path"] = string.IsNullOrWhiteSpace(koreSafeKey) ? "REQUIRED" : "OPTIONAL";

        try
        {
            var web3 = new Web3(rpcUrl);
            var block = await web3.Eth.Blocks.GetBlockNumber.SendRequestAsync();
            checks["korechain_rpc"] = $"OK block={block.Value}";

            var token = web3.Eth.GetContract(Erc20BalanceAbi, kusdv2);
            var balanceFn = token.GetFunction("balanceOf");

            var koreSafeBal = await balanceFn.CallAsync<BigInteger>(koreSafe);
            var deployerAddr = new Nethereum.Web3.Accounts.Account(
                deployerKey.StartsWith("0x", StringComparison.OrdinalIgnoreCase) ? deployerKey : "0x" + deployerKey).Address;
            var deployerBal = await balanceFn.CallAsync<BigInteger>(deployerAddr);

            checks["koresafe_kusdv2"] = FormatWhole(koreSafeBal);
            checks["deployer_kusdv2"] = FormatWhole(deployerBal);
            checks["required_kusdv2"] = requiredKusdv2Whole.ToString(CultureInfo.InvariantCulture);

            var lockSourceOk = deployerBal >= requiredRaw
                || (!string.IsNullOrWhiteSpace(koreSafeKey) && koreSafeBal >= requiredRaw)
                || (string.IsNullOrWhiteSpace(koreSafeKey) && koreSafeBal >= requiredRaw);
            checks["lock_source_balance"] = lockSourceOk ? "SUFFICIENT" : "INSUFFICIENT";

            if (!lockSourceOk)
            {
                return Blocked(checks, "Insufficient KUSDv2 at KoreSafe/deployer for lock amount");
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreChain readiness probe failed");
            checks["korechain_rpc"] = $"ERROR {ex.Message}";
            return Blocked(checks, "KoreChain RPC or balance probe failed");
        }

        try
        {
            var ethRpc = ResolveEthereumRpcUrl();
            if (string.IsNullOrWhiteSpace(ethRpc))
            {
                checks["ethereum_rpc"] = "MISSING";
                return Blocked(checks, "Ethereum RPC not configured");
            }

            return await AssessEthereumAsync(new Web3(ethRpc), ethTreasury, lockMintBridge, checks);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Ethereum readiness probe failed");
            checks["ethereum_rpc"] = $"ERROR {ex.Message}";
            return Blocked(checks, "Ethereum corridor probe failed");
        }
    }

    internal async Task<CryptoWithdrawalReadinessResult> AssessEthereumAsync(
        IWeb3 ethWeb3,
        string ethTreasury,
        string lockMintBridge,
        Dictionary<string, string> checks)
    {
        try
        {
            var ethBal = await ethWeb3.Eth.GetBalance.SendRequestAsync(
                ethTreasury, Nethereum.RPC.Eth.DTOs.BlockParameter.CreateLatest(), null);
            checks["ethereum_treasury_eth"] = Web3.Convert.FromWei(ethBal).ToString(CultureInfo.InvariantCulture);
            checks["ethereum_treasury_gas"] = ethBal >= Web3.Convert.ToWei(0.01m, Nethereum.Util.UnitConversion.EthUnit.Ether)
                ? "SUFFICIENT"
                : "LOW";

            var bridgeCode = await ethWeb3.Eth.GetCode.SendRequestAsync(
                lockMintBridge, Nethereum.RPC.Eth.DTOs.BlockParameter.CreateLatest(), null);
            checks["ethereum_lockmint_bridge"] = string.IsNullOrWhiteSpace(bridgeCode) || string.Equals(bridgeCode, "0x", StringComparison.OrdinalIgnoreCase)
                ? "NOT_DEPLOYED"
                : "DEPLOYED";

            if (checks["ethereum_treasury_gas"] != "SUFFICIENT")
            {
                return Blocked(checks, "Ethereum treasury gas below required 0.01 ETH");
            }
            if (checks["ethereum_lockmint_bridge"] != "DEPLOYED")
            {
                return Blocked(checks, "Ethereum lock/mint bridge not deployed");
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Ethereum readiness probe failed");
            checks["ethereum_rpc"] = $"ERROR {ex.Message}";
            return Blocked(checks, "Ethereum corridor probe failed");
        }

        checks["corridor"] = "READY";
        return new CryptoWithdrawalReadinessResult
        {
            Ready = true,
            Healthy = true,
            Checks = checks
        };
    }

    private CryptoWithdrawalReadinessResult Blocked(
        Dictionary<string, string> checks,
        string blocker)
    {
        _logger.LogError("Crypto withdrawal readiness blocked: {Blocker}", blocker);
        return new()
        {
            Ready = false,
            Healthy = false,
            Checks = checks,
            Blocker = blocker,
        };
    }

    private string? ResolveEnv(params string[] keys)
    {
        foreach (var key in keys)
        {
            var fromEnv = Environment.GetEnvironmentVariable(key);
            if (!string.IsNullOrWhiteSpace(fromEnv))
            {
                return fromEnv;
            }

            var fromConfig = _configuration[key.Replace("__", ":")];
            if (!string.IsNullOrWhiteSpace(fromConfig))
            {
                return fromConfig;
            }
        }

        return null;
    }

    private async Task ProbeHttpAsync(
        Dictionary<string, string> checks,
        string name,
        string baseUrl,
        string path,
        CancellationToken cancellationToken,
        bool optional = false,
        Func<System.Net.Http.Headers.AuthenticationHeaderValue>? authHeader = null)
    {
        if (string.IsNullOrWhiteSpace(baseUrl))
        {
            checks[name] = optional ? "not_configured" : "missing";
            return;
        }

        try
        {
            var client = _httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(10);
            // Token minting happens inside the try: a missing signing secret
            // (fail-closed) surfaces as an unreachable check, not a crash.
            using var request = new HttpRequestMessage(
                HttpMethod.Get, $"{baseUrl.TrimEnd('/')}{path}");
            if (authHeader != null)
            {
                request.Headers.Authorization = authHeader();
            }
            using var response = await client.SendAsync(request, cancellationToken);
            checks[name] = response.IsSuccessStatusCode ? "reachable" : $"http_{(int)response.StatusCode}";
        }
        catch (Exception ex)
        {
            checks[name] = optional ? $"optional_unavailable:{ex.Message}" : $"unreachable:{ex.Message}";
        }
    }

    private string ResolveSignerPrivateKey()
    {
        var key = _configuration["KoreChain:DeployerPrivateKey"]
            ?? _configuration["Blockchain:KoreChain:DeployerPrivateKey"]
            ?? Environment.GetEnvironmentVariable("KORECHAIN_DEPLOYER_PRIVATE_KEY")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_DEPLOYER_KEY")
            ?? Environment.GetEnvironmentVariable("KORECHAIN_MONETARY_OPERATOR_PRIVATE_KEY");
        return IsResolvableKey(key) ? key!.Trim() : string.Empty;
    }

    private string ResolveKoreSafePrivateKey()
    {
        var key = _configuration["KoreChain:Bridge:KoreSafePrivateKey"]
            ?? Environment.GetEnvironmentVariable("KORESAFE_PRIVATE_KEY")
            ?? Environment.GetEnvironmentVariable("KORESAFE_PRODUCTION_ALPHA_PRIVATE_KEY");
        return IsResolvableKey(key) ? key!.Trim() : string.Empty;
    }

    private static bool IsResolvableKey(string? key) =>
        !string.IsNullOrWhiteSpace(key)
        && !key.StartsWith("${", StringComparison.Ordinal)
        && !key.StartsWith("#{", StringComparison.Ordinal);

    private string ResolveEthereumRpcUrl()
    {
        var infuraKey = Environment.GetEnvironmentVariable("INFURA_API_KEY")
            ?? _configuration["Ethereum:InfuraApiKey"];
        if (!string.IsNullOrWhiteSpace(infuraKey) && !infuraKey.StartsWith("${", StringComparison.Ordinal))
        {
            return $"https://mainnet.infura.io/v3/{infuraKey.Trim()}";
        }
        return _configuration["Ethereum:RpcUrl"]
            ?? Environment.GetEnvironmentVariable("ETHEREUM_NODE_URL")
            ?? string.Empty;
    }

    private static BigInteger ToTokenUnits(double amount, int decimals)
    {
        var scaled = decimal.Parse(amount.ToString(CultureInfo.InvariantCulture), CultureInfo.InvariantCulture)
            * (decimal)Math.Pow(10, decimals);
        return new BigInteger(scaled);
    }

    private static string FormatWhole(BigInteger raw) =>
        ((double)raw / 1_000_000d).ToString(CultureInfo.InvariantCulture);
}
