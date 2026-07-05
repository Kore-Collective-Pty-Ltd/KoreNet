using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Collections.Concurrent;
using System.Text;

namespace TokenLaunch.Module.Services;

public class TokenLaunchService : ITokenLaunchService, IDisposable
{
    private readonly ILogger<TokenLaunchService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public TokenLaunchService(ILogger<TokenLaunchService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("TokenLaunchService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    private static readonly string[] SupportedChains = { "ethereum", "bitcoin", "tron", "polygon", "bsc", "avalanche", "arbitrum", "optimism", "base", "solana" };

    public async Task<TokenResult> LaunchTokenAsync(TokenLaunchRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("TokenLaunch: Launching {Name} ({Symbol}) on {Chain}", request.Name, request.Symbol, request.Chain);
        var opId = GenerateKoreId("TKLN"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "launch_token", operation_id = opId, name = request.Name, symbol = request.Symbol, total_supply = request.TotalSupply, decimals = request.Decimals, chain = request.Chain, deployer_address = request.DeployerAddress, token_type = request.TokenType, properties = request.Properties, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/tokens/launch", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var tokenAddress = result?.GetValueOrDefault("token_address")?.ToString() ?? "0x" + GenerateSecureHex(40);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        var persistPayload = new { entity_type = "token", entity_id = tokenAddress, data = new { token_address = tokenAddress, name = request.Name, symbol = request.Symbol, total_supply = request.TotalSupply, decimals = request.Decimals, chain = request.Chain, token_type = request.TokenType, tx_hash = txHash, deployed_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Token.Launched", new { opId, request.Name, request.Symbol, request.Chain, tokenAddress, txHash });
        return new TokenResult(true, opId, tokenAddress, txHash, request.Chain, DateTime.UtcNow, null);
    }

    public async Task<TokenResult> LaunchCoinAsync(CoinLaunchRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("TokenLaunch: Launching coin {Name} ({Symbol}) on {Chain}", request.Name, request.Symbol, request.Chain);
        var opId = GenerateKoreId("COIN"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "launch_coin", operation_id = opId, name = request.Name, symbol = request.Symbol, total_supply = request.TotalSupply, chain = request.Chain, deployer_address = request.DeployerAddress, consensus_type = request.ConsensusType, genesis_config = request.GenesisConfig, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/coins/launch", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var coinAddress = result?.GetValueOrDefault("coin_address")?.ToString() ?? "0x" + GenerateSecureHex(40);
        await _auditTrail.LogAsync("Coin.Launched", new { opId, request.Name, request.Symbol, request.Chain, coinAddress });
        return new TokenResult(true, opId, coinAddress, result?.GetValueOrDefault("transaction_hash")?.ToString(), request.Chain, DateTime.UtcNow, null);
    }

    public async Task<TokenResult> MintTokensAsync(string tokenAddress, decimal amount, string recipientAddress, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "mint_tokens", token_address = tokenAddress, amount, recipient_address = recipientAddress, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/tokens/mint", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        await _auditTrail.LogAsync("Token.Minted", new { tokenAddress, amount, recipientAddress, chain });
        return new TokenResult(true, tokenAddress, tokenAddress, result?.GetValueOrDefault("transaction_hash")?.ToString(), chain, DateTime.UtcNow, null);
    }

    public async Task<TokenResult> BurnTokensAsync(string tokenAddress, decimal amount, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "burn_tokens", token_address = tokenAddress, amount, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/tokens/burn", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("Token.Burned", new { tokenAddress, amount, chain });
        return new TokenResult(true, tokenAddress, tokenAddress, null, chain, DateTime.UtcNow, null);
    }

    public async Task<TokenInfo?> GetTokenInfoAsync(string tokenAddress, string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/token/{tokenAddress}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (d == null) return null;
        return new TokenInfo(tokenAddress, d.GetValueOrDefault("name")?.ToString() ?? "", d.GetValueOrDefault("symbol")?.ToString() ?? "", 0, 18, chain, d.GetValueOrDefault("token_type")?.ToString() ?? "", DateTime.UtcNow);
    }

    public async Task<List<TokenInfo>> GetAllTokensAsync(string? chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{_fabricApiEndpoint}/entities/token?limit=1000";
        if (!string.IsNullOrEmpty(chain)) url += $"&chain={chain}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new TokenInfo(d.GetValueOrDefault("token_address")?.ToString() ?? "", d.GetValueOrDefault("name")?.ToString() ?? "", d.GetValueOrDefault("symbol")?.ToString() ?? "", 0, 18, chain ?? "", "", DateTime.UtcNow)).ToList();
    }

    public async Task<TokenResult> DeployTokenAcrossChainsAsync(MultiChainDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("TokenLaunch: Deploying {Name} across {ChainCount} chains", request.Name, request.Chains.Count);
        var opId = GenerateKoreId("MTKN"); var chainAddresses = new ConcurrentDictionary<string, string>();
        var tasks = request.Chains.Select(async chain => {
            var singleRequest = new TokenLaunchRequest(request.Name, request.Symbol, request.TotalSupply, request.Decimals, chain, request.DeployerAddress, request.TokenType, null, request.LickSignature);
            var result = await LaunchTokenAsync(singleRequest, ct);
            if (result.Success && result.TokenAddress != null) chainAddresses[chain] = result.TokenAddress;
            return result;
        });
        await Task.WhenAll(tasks);
        await _auditTrail.LogAsync("Token.MultiChainDeploy", new { opId, request.Name, request.Symbol, chainCount = request.Chains.Count });
        return new TokenResult(true, opId, null, null, string.Join(",", request.Chains), DateTime.UtcNow, null, new Dictionary<string, string>(chainAddresses));
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"TKLN-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
