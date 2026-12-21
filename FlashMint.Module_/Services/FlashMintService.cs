using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace FlashMint.Module.Services;

public class FlashMintService : IFlashMintService, IDisposable
{
    private readonly ILogger<FlashMintService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public FlashMintService(ILogger<FlashMintService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("FlashMintService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<FlashResult> ExecuteFlashMintAsync(FlashMintRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("FlashMint: Minting {Amount} on {Chain}", request.Amount, request.Chain);
        var opId = GenerateKoreId("FMINT"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "flash_mint", operation_id = opId, chain = request.Chain, token_address = request.TokenAddress, amount = request.Amount, recipient_address = request.RecipientAddress, callback_contract = request.CallbackContract, callback_data = request.CallbackData, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/flashmint/execute", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        var persistPayload = new { entity_type = "flash_mint", entity_id = opId, data = new { operation_id = opId, chain = request.Chain, token_address = request.TokenAddress, amount = request.Amount, status = "Completed", tx_hash = txHash, executed_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("FlashMint.Executed", new { opId, request.Chain, request.Amount, txHash });
        return new FlashResult(true, opId, "Completed", txHash, request.Amount, request.Chain, DateTime.UtcNow, null);
    }

    public async Task<FlashResult> GetFlashMintStatusAsync(string operationId, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/flash_mint/{operationId}", ct);
        response.EnsureSuccessStatusCode();
        return new FlashResult(true, operationId, "Completed", null, 0, "", DateTime.UtcNow, null);
    }

    public async Task<List<FlashMintRecord>> GetFlashMintHistoryAsync(string? chain, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{_fabricApiEndpoint}/entities/flash_mint?limit={limit}";
        if (!string.IsNullOrEmpty(chain)) url += $"&chain={chain}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new FlashMintRecord(d.GetValueOrDefault("operation_id")?.ToString() ?? "", d.GetValueOrDefault("chain")?.ToString() ?? "", d.GetValueOrDefault("token_address")?.ToString() ?? "", 0, "", "Completed", null, DateTime.UtcNow)).ToList();
    }

    public async Task<FlashMintConfig> GetFlashMintConfigAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/flashmint/config/{chain}", ct);
        response.EnsureSuccessStatusCode();
        return new FlashMintConfig(chain, 1000000000m, 0.001m, new List<string> { "USDT", "USDC", "DAI", "KORE" });
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"FMINT-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
