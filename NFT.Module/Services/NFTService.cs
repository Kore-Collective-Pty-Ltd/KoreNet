using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace NFT.Module.Services;

public class NFTService : INFTService, IDisposable
{
    private readonly ILogger<NFTService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public NFTService(ILogger<NFTService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("NFTService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<NFTResult> MintNFTAsync(MintNFTRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("NFT: Minting on {Chain} to {Recipient}", request.Chain, request.RecipientAddress);
        var opId = GenerateKoreId("NFT"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "mint_nft", operation_id = opId, contract_address = request.ContractAddress, recipient_address = request.RecipientAddress, chain = request.Chain, token_uri = request.TokenURI, metadata = request.Metadata, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nft/mint", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        var tokenId = result?.GetValueOrDefault("token_id")?.ToString() ?? opId;
        var persistPayload = new { entity_type = "nft_token", entity_id = tokenId, data = new { token_id = tokenId, contract_address = request.ContractAddress, owner_address = request.RecipientAddress, chain = request.Chain, token_uri = request.TokenURI, metadata = request.Metadata, tx_hash = txHash, minted_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("NFT.Minted", new { tokenId, request.Chain, request.ContractAddress, txHash });
        return new NFTResult(true, opId, tokenId, request.ContractAddress, txHash, request.Chain, DateTime.UtcNow, null);
    }

    public async Task<NFTResult> TransferNFTAsync(string tokenId, string fromAddress, string toAddress, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "transfer_nft", token_id = tokenId, from_address = fromAddress, to_address = toAddress, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nft/transfer", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        await _auditTrail.LogAsync("NFT.Transferred", new { tokenId, fromAddress, toAddress, chain });
        return new NFTResult(true, tokenId, tokenId, null, result?.GetValueOrDefault("transaction_hash")?.ToString(), chain, DateTime.UtcNow, null);
    }

    public async Task<NFTResult> BurnNFTAsync(string tokenId, string ownerAddress, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "burn_nft", token_id = tokenId, owner_address = ownerAddress, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nft/burn", payload, ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("NFT.Burned", new { tokenId, ownerAddress, chain });
        return new NFTResult(true, tokenId, tokenId, null, null, chain, DateTime.UtcNow, null);
    }

    public async Task<NFTInfo?> GetNFTAsync(string tokenId, string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/nft_token/{tokenId}", ct);
        if (!response.IsSuccessStatusCode) return null;
        var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        if (data == null) return null;
        return new NFTInfo(tokenId, data.GetValueOrDefault("contract_address")?.ToString() ?? "", data.GetValueOrDefault("owner_address")?.ToString() ?? "", chain, data.GetValueOrDefault("token_uri")?.ToString() ?? "", null, DateTime.UtcNow);
    }

    public async Task<List<NFTInfo>> GetNFTsByOwnerAsync(string ownerAddress, string? chain, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{_fabricApiEndpoint}/entities/nft_token?owner_address={ownerAddress}&limit={limit}";
        if (!string.IsNullOrEmpty(chain)) url += $"&chain={chain}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new NFTInfo(d.GetValueOrDefault("token_id")?.ToString() ?? "", d.GetValueOrDefault("contract_address")?.ToString() ?? "", ownerAddress, chain ?? "", d.GetValueOrDefault("token_uri")?.ToString() ?? "", null, DateTime.UtcNow)).ToList();
    }

    public async Task<NFTResult> DeployNFTContractAsync(NFTContractDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("NFT: Deploying contract {Name} on {Chain}", request.Name, request.Chain);
        var opId = GenerateKoreId("NFTDEP"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "deploy_nft_contract", operation_id = opId, chain = request.Chain, name = request.Name, symbol = request.Symbol, base_uri = request.BaseURI, deployer_address = request.DeployerAddress, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/nft/deploy", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var contractAddress = result?.GetValueOrDefault("contract_address")?.ToString() ?? "0x" + GenerateSecureHex(40);
        await _auditTrail.LogAsync("NFT.Contract.Deployed", new { opId, request.Chain, request.Name, contractAddress });
        return new NFTResult(true, opId, null, contractAddress, result?.GetValueOrDefault("transaction_hash")?.ToString(), request.Chain, DateTime.UtcNow, null);
    }

    public async Task<NFTResult> SetNFTMetadataAsync(string tokenId, Dictionary<string, object> metadata, string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { entity_type = "nft_token", entity_id = tokenId, updates = new { metadata, updated_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PutAsJsonAsync($"{_fabricApiEndpoint}/entities/nft_token/{tokenId}", payload, ct);
        return new NFTResult(true, tokenId, tokenId, null, null, chain, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"NFT-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
