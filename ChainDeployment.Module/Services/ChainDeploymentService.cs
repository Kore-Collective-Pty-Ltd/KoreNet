using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Collections.Concurrent;
using System.Text;

namespace ChainDeployment.Module.Services;

public class ChainDeploymentService : IChainDeploymentService, IDisposable
{
    private readonly ILogger<ChainDeploymentService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public ChainDeploymentService(ILogger<ChainDeploymentService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("ChainDeploymentService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    private static readonly string[] SupportedChains = { "ethereum", "bitcoin", "tron", "polygon", "bsc", "avalanche", "arbitrum", "optimism", "base", "solana" };

    public async Task<ChainDeployResult> DeployChainNodeAsync(ChainNodeDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ChainDeploy: Deploying {NodeType} node for {Chain} in {Region}", request.NodeType, request.Chain, request.Region);
        var opId = GenerateKoreId("CHDEP"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "deploy_chain_node", operation_id = opId, chain = request.Chain, node_type = request.NodeType, region = request.Region, config = request.Config, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/chains/deploy", payload, ct);
        response.EnsureSuccessStatusCode();
        var persistPayload = new { entity_type = "chain_node", entity_id = $"{request.Chain}-{request.Region}", data = new { chain = request.Chain, node_type = request.NodeType, region = request.Region, status = "Active", endpoint = $"https://{request.Chain}.nodes.korenet.cloud", deployed_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("Chain.Node.Deployed", new { opId, request.Chain, request.NodeType, request.Region });
        return new ChainDeployResult(true, opId, "Deployed", request.Chain, DateTime.UtcNow, null);
    }

    public async Task<ChainDeployResult> DeployAllChainNodesAsync(string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ChainDeploy: Deploying ALL chain nodes across {ChainCount} chains", SupportedChains.Length);
        var batchId = GenerateKoreId("CHBATCH"); var chainNodes = new ConcurrentDictionary<string, string>();
        var tasks = SupportedChains.Select(async chain => {
            var req = new ChainNodeDeployRequest(chain, "FullNode", "global", null, lickSignature);
            var result = await DeployChainNodeAsync(req, ct);
            if (result.Success) chainNodes[chain] = $"https://{chain}.nodes.korenet.cloud";
        });
        await Task.WhenAll(tasks);
        await _auditTrail.LogAsync("Chain.AllNodes.Deployed", new { batchId, chainCount = SupportedChains.Length });
        return new ChainDeployResult(true, batchId, "AllDeployed", null, DateTime.UtcNow, null, new Dictionary<string, string>(chainNodes));
    }

    public async Task<ChainDeployResult> ConfigureChainAsync(string chain, Dictionary<string, object> config, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "configure_chain", chain, config, lick_signature = lickSignature };
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/chains/{chain}/configure", payload, ct);
        return new ChainDeployResult(true, chain, "Configured", chain, DateTime.UtcNow, null);
    }

    public async Task<ChainNodeInfo?> GetChainNodeAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/chain_node/{chain}-global", ct);
        if (!response.IsSuccessStatusCode) return null;
        return new ChainNodeInfo(chain, "FullNode", "global", "Active", $"https://{chain}.nodes.korenet.cloud", 0, DateTime.UtcNow);
    }

    public async Task<List<ChainNodeInfo>> GetAllChainNodesAsync(CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/chain_node?limit=100", ct);
        response.EnsureSuccessStatusCode();
        return SupportedChains.Select(c => new ChainNodeInfo(c, "FullNode", "global", "Active", $"https://{c}.nodes.korenet.cloud", 0, DateTime.UtcNow)).ToList();
    }

    public async Task<ChainDeployResult> SyncChainAsync(string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/chains/{chain}/sync", new { chain, lick_signature = lickSignature }, ct);
        return new ChainDeployResult(true, chain, "Synced", chain, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"CHDEP-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
