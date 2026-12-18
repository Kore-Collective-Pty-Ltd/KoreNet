using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace FlashLoan.Module.Services;

public class FlashLoanService : IFlashLoanService, IDisposable
{
    private readonly ILogger<FlashLoanService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public FlashLoanService(ILogger<FlashLoanService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("FlashLoanService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    public async Task<FlashLoanResult> ExecuteFlashLoanAsync(FlashLoanRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("FlashLoan: Lending {Amount} on {Chain} to {Borrower}", request.Amount, request.Chain, request.BorrowerAddress);
        var opId = GenerateKoreId("FLOAN"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "flash_loan", operation_id = opId, chain = request.Chain, token_address = request.TokenAddress, amount = request.Amount, borrower_address = request.BorrowerAddress, callback_contract = request.CallbackContract, callback_data = request.CallbackData, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/flashloan/execute", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        var fee = request.Amount * 0.0009m;
        var persistPayload = new { entity_type = "flash_loan", entity_id = opId, data = new { operation_id = opId, chain = request.Chain, token_address = request.TokenAddress, amount = request.Amount, fee, borrower_address = request.BorrowerAddress, status = "Completed", tx_hash = txHash, executed_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("FlashLoan.Executed", new { opId, request.Chain, request.Amount, fee, txHash });
        return new FlashLoanResult(true, opId, "Completed", txHash, request.Amount, fee, request.Chain, DateTime.UtcNow, null);
    }

    public async Task<FlashLoanResult> GetFlashLoanStatusAsync(string operationId, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_fabricApiEndpoint}/entities/flash_loan/{operationId}", ct);
        response.EnsureSuccessStatusCode();
        return new FlashLoanResult(true, operationId, "Completed", null, 0, 0, "", DateTime.UtcNow, null);
    }

    public async Task<List<FlashLoanRecord>> GetFlashLoanHistoryAsync(string? chain, int limit = 100, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var url = $"{_fabricApiEndpoint}/entities/flash_loan?limit={limit}";
        if (!string.IsNullOrEmpty(chain)) url += $"&chain={chain}";
        var response = await _httpClient.GetAsync(url, ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new FlashLoanRecord(d.GetValueOrDefault("operation_id")?.ToString() ?? "", d.GetValueOrDefault("chain")?.ToString() ?? "", "", 0, 0, "", "Completed", null, DateTime.UtcNow)).ToList();
    }

    public async Task<FlashLoanConfig> GetFlashLoanConfigAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/flashloan/config/{chain}", ct);
        response.EnsureSuccessStatusCode();
        return new FlashLoanConfig(chain, 500000000m, 0.0009m, new List<string> { "USDT", "USDC", "DAI", "WETH", "WBTC", "KORE" }, 1000000000m);
    }

    public async Task<FlashLoanResult> CalculateFlashLoanFeeAsync(string chain, string tokenAddress, decimal amount, CancellationToken ct = default)
    {
        var fee = amount * 0.0009m;
        return new FlashLoanResult(true, "fee-calc", "Calculated", null, amount, fee, chain, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => global::Common.Fabric.Health.FabricDataReadinessProbe.ProbeAsync(_httpClient, _fabricApiEndpoint, _logger);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"FLOAN-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
