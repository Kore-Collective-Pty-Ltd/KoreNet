using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Collections.Concurrent;
using System.Text;

namespace BridgeDeployment.Module.Services;

public class BridgeDeploymentService : IBridgeDeploymentService, IDisposable
{
    private readonly ILogger<BridgeDeploymentService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public BridgeDeploymentService(ILogger<BridgeDeploymentService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("BridgeDeploymentService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    private static readonly string[] SupportedChains = { "ethereum", "bitcoin", "tron", "polygon", "bsc", "avalanche", "arbitrum", "optimism", "base", "solana" };

    public async Task<BridgeResult> DeployBridgeAsync(BridgeDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Bridge: Deploying {BridgeType} bridge {Src}->{Dst}", request.BridgeType, request.SourceChain, request.DestinationChain);
        var bridgeId = GenerateKoreId("BRG");
        var payload = new { operation = "deploy_bridge", bridge_id = bridgeId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, bridge_type = request.BridgeType, deployer_address = request.DeployerAddress, config = request.Config, lick_signature = request.LickSignature };
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_koreChainEndpoint}/bridge/deploy", payload), ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = NullIfBlank(result?.GetValueOrDefault("transaction_hash")?.ToString());
        var contractAddress = NullIfBlank(result?.GetValueOrDefault("contract_address")?.ToString());

        // Fail closed: without a transaction hash from KoreChain there is no evidence a bridge
        // contract was deployed, and a synthesised address or hash would be fabricated.
        if (txHash is null)
        {
            const string reason = "FAIL-CLOSED: KoreChain returned no transaction_hash for the bridge deployment, so no on-chain deployment can be confirmed. No contract address or transaction hash is reported.";
            await _auditTrail.LogAsync("Bridge.DeployRejected", new { bridgeId, request.SourceChain, request.DestinationChain, request.BridgeType, reason, evidence_basis = "KoreChain bridge/deploy response contained no transaction_hash" });
            _logger.LogError("Bridge deployment rejected for {BridgeId}: {Reason}", bridgeId, reason);
            return new BridgeResult(false, bridgeId, null, "DeployUnconfirmed", null, DateTime.UtcNow, reason);
        }

        var persistPayload = new { entity_type = "bridge", entity_id = bridgeId, data = new { bridge_id = bridgeId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, bridge_type = request.BridgeType, status = "Active", contract_address = contractAddress, tx_hash = txHash, deployed_at = DateTime.UtcNow.ToString("O"), evidence_basis = "contract_address and tx_hash exactly as returned by KoreChain bridge/deploy; null when KoreChain did not supply them" } };
        await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_fabricApiEndpoint}/entities", persistPayload), ct);
        await _auditTrail.LogAsync("Bridge.Deployed", new { bridgeId, request.SourceChain, request.DestinationChain, request.BridgeType, txHash, contractAddress });
        return new BridgeResult(true, bridgeId, bridgeId, "Active", txHash, DateTime.UtcNow, null);
    }

    public async Task<BridgeResult> ActivateBridgeAsync(string bridgeId, string lickSignature, CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Put, $"{_fabricApiEndpoint}/entities/bridge/{bridgeId}", new { updates = new { status = "Active" } }), ct);
        if (!response.IsSuccessStatusCode)
        {
            var reason = $"FAIL-CLOSED: bridge state store rejected the activation update (HTTP {(int)response.StatusCode}). Bridge status is unchanged and unconfirmed.";
            await _auditTrail.LogAsync("Bridge.ActivateRejected", new { bridgeId, statusCode = (int)response.StatusCode, evidence_basis = "non-success HTTP status from the bridge entity store" });
            return new BridgeResult(false, bridgeId, bridgeId, "Unknown", null, DateTime.UtcNow, reason);
        }
        return new BridgeResult(true, bridgeId, bridgeId, "Active", null, DateTime.UtcNow, null);
    }

    public async Task<BridgeResult> DeactivateBridgeAsync(string bridgeId, string reason, string lickSignature, CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Put, $"{_fabricApiEndpoint}/entities/bridge/{bridgeId}", new { updates = new { status = "Inactive", reason } }), ct);
        if (!response.IsSuccessStatusCode)
        {
            var failure = $"FAIL-CLOSED: bridge state store rejected the deactivation update (HTTP {(int)response.StatusCode}). Bridge status is unchanged and unconfirmed.";
            await _auditTrail.LogAsync("Bridge.DeactivateRejected", new { bridgeId, statusCode = (int)response.StatusCode, evidence_basis = "non-success HTTP status from the bridge entity store" });
            return new BridgeResult(false, bridgeId, bridgeId, "Unknown", null, DateTime.UtcNow, failure);
        }
        return new BridgeResult(true, bridgeId, bridgeId, "Inactive", null, DateTime.UtcNow, null);
    }

    public async Task<BridgeResult> TransferViaBridgeAsync(BridgeTransferRequest request, CancellationToken ct = default)
    {
        var opId = GenerateKoreId("BXFR");
        var payload = new { operation = "bridge_transfer", operation_id = opId, bridge_id = request.BridgeId, from_address = request.FromAddress, to_address = request.ToAddress, amount = request.Amount, currency = request.Currency, lick_signature = request.LickSignature };
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Post, $"{_koreChainEndpoint}/bridge/transfer", payload), ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = NullIfBlank(result?.GetValueOrDefault("transaction_hash")?.ToString());

        // Fail closed: a transfer with no transaction hash has not been shown to have settled.
        if (txHash is null)
        {
            const string reason = "FAIL-CLOSED: KoreChain returned no transaction_hash for the bridge transfer, so settlement cannot be confirmed.";
            await _auditTrail.LogAsync("Bridge.TransferUnconfirmed", new { opId, request.BridgeId, request.Amount, request.Currency, reason, evidence_basis = "KoreChain bridge/transfer response contained no transaction_hash" });
            _logger.LogError("Bridge transfer unconfirmed for {OperationId}: {Reason}", opId, reason);
            return new BridgeResult(false, opId, request.BridgeId, "Unconfirmed", null, DateTime.UtcNow, reason);
        }

        await _auditTrail.LogAsync("Bridge.Transfer", new { opId, request.BridgeId, request.Amount, request.Currency, txHash });
        return new BridgeResult(true, opId, request.BridgeId, "Completed", txHash, DateTime.UtcNow, null);
    }

    public async Task<BridgeInfo?> GetBridgeAsync(string bridgeId, CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/bridge/{bridgeId}", null), ct);
        if (!response.IsSuccessStatusCode) return null;
        var d = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (d == null) return null;
        return new BridgeInfo(bridgeId, d.GetValueOrDefault("source_chain")?.ToString() ?? "", d.GetValueOrDefault("destination_chain")?.ToString() ?? "", d.GetValueOrDefault("bridge_type")?.ToString() ?? "", d.GetValueOrDefault("status")?.ToString() ?? "", d.GetValueOrDefault("contract_address")?.ToString() ?? "", DateTime.UtcNow);
    }

    public async Task<List<BridgeInfo>> GetAllBridgesAsync(CancellationToken ct = default)
    {
        var response = await _httpClient.SendAsync(BuildLickRequest(HttpMethod.Get, $"{_fabricApiEndpoint}/entities/bridge?limit=1000", null), ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new BridgeInfo(d.GetValueOrDefault("bridge_id")?.ToString() ?? "", d.GetValueOrDefault("source_chain")?.ToString() ?? "", d.GetValueOrDefault("destination_chain")?.ToString() ?? "", d.GetValueOrDefault("bridge_type")?.ToString() ?? "", d.GetValueOrDefault("status")?.ToString() ?? "", d.GetValueOrDefault("contract_address")?.ToString() ?? "", DateTime.UtcNow)).ToList();
    }

    public async Task<BridgeResult> DeployAllBridgesAsync(string lickSignature, CancellationToken ct = default)
    {
        _logger.LogInformation("Bridge: Deploying ALL bridges across all chains in parallel");

        // Fail closed: bulk deploy previously supplied a randomly generated deployer address,
        // which is not a key this platform controls. A configured deployer is now required.
        var deployerAddress = _configuration["Bridge:DeployerAddress"] ?? Environment.GetEnvironmentVariable("BRIDGE_DEPLOYER_ADDRESS");
        if (string.IsNullOrWhiteSpace(deployerAddress))
        {
            const string reason = "FAIL-CLOSED: no bridge deployer address is configured (Bridge:DeployerAddress / BRIDGE_DEPLOYER_ADDRESS). Bulk bridge deployment will not proceed with a synthesised deployer.";
            await _auditTrail.LogAsync("Bridge.AllDeployRejected", new { reason, evidence_basis = "no deployer address present in configuration or environment" });
            _logger.LogError("Bulk bridge deployment rejected: {Reason}", reason);
            return new BridgeResult(false, GenerateKoreId("ABRG"), null, "DeployerUnconfigured", null, DateTime.UtcNow, reason);
        }

        var deployedBridges = new ConcurrentDictionary<string, string>();
        var bridgePairs = new List<(string src, string dst)>();
        for (int i = 0; i < SupportedChains.Length; i++)
            for (int j = i + 1; j < SupportedChains.Length; j++)
                bridgePairs.Add((SupportedChains[i], SupportedChains[j]));

        var tasks = bridgePairs.Select(async pair => {
            var req = new BridgeDeployRequest(pair.src, pair.dst, "LockAndMint", deployerAddress, null, lickSignature);
            var result = await DeployBridgeAsync(req, ct);
            if (result.Success && result.BridgeId != null) deployedBridges[$"{pair.src}-{pair.dst}"] = result.BridgeId;
        });
        await Task.WhenAll(tasks);
        var attempted = bridgePairs.Count;
        await _auditTrail.LogAsync("Bridge.AllDeployed", new { attempted, confirmed = deployedBridges.Count, evidence_basis = "confirmed counts only bridges for which KoreChain returned a transaction_hash" });
        var status = deployedBridges.Count == attempted ? "AllDeployed" : "PartiallyDeployed";
        return new BridgeResult(deployedBridges.Count == attempted, GenerateKoreId("ABRG"), null, status, null, DateTime.UtcNow,
            deployedBridges.Count == attempted ? null : $"{deployedBridges.Count} of {attempted} bridge deployments were confirmed on-chain.",
            new Dictionary<string, string>(deployedBridges));
    }

    // Health reflects process liveness only; no chain or downstream dependency is probed.
    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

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
        req.Headers.Add("x-sentinel-trace", $"BRG-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
        if (body != null) req.Content = JsonContent.Create(body);
        return req;
    }
    public void Dispose() => _grpcChannel?.Dispose();
}
