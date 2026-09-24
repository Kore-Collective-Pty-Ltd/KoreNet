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
        var opId = GenerateKoreId("CHDEP");
        var payload = new { operation = "deploy_chain_node", operation_id = opId, chain = request.Chain, node_type = request.NodeType, region = request.Region, config = request.Config, lick_signature = request.LickSignature };
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_koreChainEndpoint}/chains/deploy", payload), ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var endpoint = NullIfBlank(result?.GetValueOrDefault("endpoint")?.ToString());
        var reportedStatus = NullIfBlank(result?.GetValueOrDefault("status")?.ToString());

        // Fail closed: without an endpoint from KoreChain there is no evidence a node was
        // provisioned, and a constructed hostname would be an unverified assertion.
        if (endpoint is null)
        {
            const string reason = "FAIL-CLOSED: KoreChain returned no endpoint for the chain-node deployment, so provisioning cannot be confirmed. No node endpoint or Active status is reported.";
            await _auditTrail.LogAsync("Chain.Node.DeployRejected", new { opId, request.Chain, request.NodeType, request.Region, reason, evidence_basis = "KoreChain chains/deploy response contained no endpoint" });
            _logger.LogError("Chain node deployment rejected for {OperationId}: {Reason}", opId, reason);
            return new ChainDeployResult(false, opId, "DeployUnconfirmed", request.Chain, DateTime.UtcNow, reason);
        }

        var persistPayload = new { entity_type = "chain_node", entity_id = $"{request.Chain}-{request.Region}", data = new { chain = request.Chain, node_type = request.NodeType, region = request.Region, status = reportedStatus ?? "Unknown", endpoint, deployed_at = DateTime.UtcNow.ToString("O"), evidence_basis = "endpoint and status exactly as returned by KoreChain chains/deploy" } };
        await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_fabricApiEndpoint}/entities", persistPayload), ct);
        await _auditTrail.LogAsync("Chain.Node.Deployed", new { opId, request.Chain, request.NodeType, request.Region, endpoint, reportedStatus });
        return new ChainDeployResult(true, opId, "Deployed", request.Chain, DateTime.UtcNow, null);
    }

    public async Task<ChainDeployResult> DeployAllChainNodesAsync(string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("ChainDeploy: Deploying ALL chain nodes across {ChainCount} chains", SupportedChains.Length);
        var batchId = GenerateKoreId("CHBATCH"); var chainNodes = new ConcurrentDictionary<string, string>();
        var tasks = SupportedChains.Select(async chain => {
            var req = new ChainNodeDeployRequest(chain, "FullNode", "global", null, lickSignature);
            var result = await DeployChainNodeAsync(req, ct);
            if (result.Success) chainNodes[chain] = result.Status;
        });
        await Task.WhenAll(tasks);
        await _auditTrail.LogAsync("Chain.AllNodes.Deployed", new { batchId, attempted = SupportedChains.Length, confirmed = chainNodes.Count, evidence_basis = "confirmed counts only chains for which KoreChain returned a node endpoint" });
        var allConfirmed = chainNodes.Count == SupportedChains.Length;
        return new ChainDeployResult(allConfirmed, batchId, allConfirmed ? "AllDeployed" : "PartiallyDeployed", null, DateTime.UtcNow,
            allConfirmed ? null : $"{chainNodes.Count} of {SupportedChains.Length} chain-node deployments were confirmed.",
            new Dictionary<string, string>(chainNodes));
    }

    public async Task<ChainDeployResult> ConfigureChainAsync(string chain, Dictionary<string, object> config, string lickSignature, CancellationToken ct = default)
    {
        var payload = new { operation = "configure_chain", chain, config, lick_signature = lickSignature };
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_koreChainEndpoint}/chains/{chain}/configure", payload), ct);
        if (!response.IsSuccessStatusCode)
        {
            var reason = $"FAIL-CLOSED: KoreChain rejected the configure request (HTTP {(int)response.StatusCode}). Chain configuration is unchanged and unconfirmed.";
            await _auditTrail.LogAsync("Chain.ConfigureRejected", new { chain, statusCode = (int)response.StatusCode, evidence_basis = "non-success HTTP status from KoreChain chains/configure" });
            return new ChainDeployResult(false, chain, "ConfigureUnconfirmed", chain, DateTime.UtcNow, reason);
        }
        return new ChainDeployResult(true, chain, "Configured", chain, DateTime.UtcNow, null);
    }

    public async Task<ChainNodeInfo?> GetChainNodeAsync(string chain, CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/chain_node/{chain}-global", null), ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (d == null) return null;
        var endpoint = NullIfBlank(d.GetValueOrDefault("endpoint")?.ToString());
        var latestBlock = long.TryParse(d.GetValueOrDefault("latest_block")?.ToString(), out var lb) ? lb : 0L;
        return new ChainNodeInfo(
            chain,
            NullIfBlank(d.GetValueOrDefault("node_type")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("region")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("status")?.ToString()) ?? "Unknown",
            endpoint ?? string.Empty,
            latestBlock,
            DateTime.UtcNow);
    }

    public async Task<List<ChainNodeInfo>> GetAllChainNodesAsync(CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/chain_node?limit=100", null), ct);
        response.EnsureSuccessStatusCode();
        // Only nodes recorded in the entity store are returned. The supported-chain list is a
        // declaration of intent and must never be rendered as a set of live Active nodes.
        var records = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return records.Select(d => new ChainNodeInfo(
            NullIfBlank(d.GetValueOrDefault("chain")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("node_type")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("region")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("status")?.ToString()) ?? "Unknown",
            NullIfBlank(d.GetValueOrDefault("endpoint")?.ToString()) ?? string.Empty,
            long.TryParse(d.GetValueOrDefault("latest_block")?.ToString(), out var lb) ? lb : 0L,
            DateTime.UtcNow)).ToList();
    }

    public async Task<ChainDeployResult> SyncChainAsync(string chain, string lickSignature, CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_koreChainEndpoint}/chains/{chain}/sync", new { chain, lick_signature = lickSignature }), ct);
        if (!response.IsSuccessStatusCode)
        {
            var reason = $"FAIL-CLOSED: KoreChain rejected the sync request (HTTP {(int)response.StatusCode}). Chain sync is unconfirmed.";
            await _auditTrail.LogAsync("Chain.SyncRejected", new { chain, statusCode = (int)response.StatusCode, evidence_basis = "non-success HTTP status from KoreChain chains/sync" });
            return new ChainDeployResult(false, chain, "SyncUnconfirmed", chain, DateTime.UtcNow, reason);
        }
        return new ChainDeployResult(true, chain, "Synced", chain, DateTime.UtcNow, null);
    }

    // Health reflects process liveness only; no chain or downstream dependency is probed.
    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private static string? NullIfBlank(string? value) => string.IsNullOrWhiteSpace(value) ? null : value;

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private HttpRequestMessage BuildLickRequest(HttpMethod method, string url, object? body)
    {
        var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        var sig = ComputeLickSignature($"\n{ts}");
        var req = new HttpRequestMessage(method, url);
        req.Headers.Add("x-lick-ts", ts);
        req.Headers.Add("x-lick-sig", sig);
        req.Headers.Add("x-sentinel-trace", $"CHDEP-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        if (body != null) req.Content = JsonContent.Create(body);
        return req;
    }
    public void Dispose() => _grpcChannel?.Dispose();
}
