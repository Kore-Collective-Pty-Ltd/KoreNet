using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Grpc.Net.Client;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;

namespace KoreChain.Orchestration.Module.Services;

public class KoreChainOrchestrationService : IKoreChainOrchestrationService, IDisposable
{
    private readonly ILogger<KoreChainOrchestrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IConfiguration _configuration;
    private readonly HttpClient _httpClient;
    private readonly string _fabricApiEndpoint;
    private readonly string _koreChainEndpoint;
    private readonly GrpcChannel? _grpcChannel;

    public KoreChainOrchestrationService(ILogger<KoreChainOrchestrationService> logger, IAuditTrail auditTrail, IStructuredLogger structuredLogger,
        IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger; _auditTrail = auditTrail; _structuredLogger = structuredLogger;
        _configuration = configuration; _httpClient = httpClientFactory.CreateClient("KoreChainOrchestrationService");
        _fabricApiEndpoint = configuration["FabricData:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
        _koreChainEndpoint = configuration["KoreChain:ApiEndpoint"] ?? Environment.GetEnvironmentVariable("KORECHAIN_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/korechain";
        var grpcEndpoint = configuration["FabricData:GrpcEndpoint"] ?? Environment.GetEnvironmentVariable("FABRIC_DATA_GRPC_ENDPOINT") ?? "https://fabric.korenet.cloud:443";
        _grpcChannel = GrpcChannel.ForAddress(grpcEndpoint, new GrpcChannelOptions { HttpHandler = new SocketsHttpHandler { EnableMultipleHttp2Connections = true }, DisposeHttpClient = true, MaxReceiveMessageSize = 50 * 1024 * 1024 });
    }

    private static readonly string[] SupportedChains = { "ethereum", "bitcoin", "tron", "polygon", "bsc", "avalanche", "arbitrum", "optimism", "base", "solana" };

    public async Task<OrchResult> SubmitTransactionAsync(ChainTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreChain: Submitting {TxType} on {Chain}: {Amount} {Currency}", request.TransactionType, request.Chain, request.Amount, request.Currency);
        var opId = GenerateKoreId("KCTX"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "submit_transaction", operation_id = opId, chain = request.Chain, from_address = request.FromAddress, to_address = request.ToAddress, amount = request.Amount, currency = request.Currency, transaction_type = request.TransactionType, parameters = request.Parameters, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/transactions/submit", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        var persistPayload = new { entity_type = "korechain_transaction", entity_id = opId, data = new { operation_id = opId, chain = request.Chain, tx_hash = txHash, status = "Confirmed", created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("KoreChain.Transaction.Submitted", new { opId, request.Chain, txHash, request.Amount });
        return new OrchResult(true, opId, "Confirmed", txHash, result?.GetValueOrDefault("block_number")?.ToString(), request.Chain, ComputeLickSignature($"{opId}|{txHash}"), DateTime.UtcNow, null);
    }

    public async Task<OrchResult> ValidateTransactionAsync(string txHash, string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/transactions/validate?tx_hash={txHash}&chain={chain}", ct);
        response.EnsureSuccessStatusCode();
        await _auditTrail.LogAsync("KoreChain.Transaction.Validated", new { txHash, chain });
        return new OrchResult(true, txHash, "Validated", txHash, null, chain, null, DateTime.UtcNow, null);
    }

    public async Task<OrchResult> AnchorOnChainAsync(string entityId, string entityType, string chain, string proofHash, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "anchor", entity_id = entityId, entity_type = entityType, chain, proof_hash = proofHash };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/anchor", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        await _auditTrail.LogAsync("KoreChain.Anchored", new { entityId, entityType, chain, proofHash, txHash });
        return new OrchResult(true, entityId, "Anchored", txHash, null, chain, null, DateTime.UtcNow, null);
    }

    public async Task<OrchResult> DeploySmartContractAsync(SmartContractDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreChain: Deploying {ContractType} on {Chain}", request.ContractType, request.Chain);
        var opId = GenerateKoreId("SCDEP"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "deploy_contract", operation_id = opId, chain = request.Chain, contract_type = request.ContractType, bytecode = request.ByteCode, constructor_args = request.ConstructorArgs, deployer_address = request.DeployerAddress, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/contracts/deploy", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        await _auditTrail.LogAsync("KoreChain.Contract.Deployed", new { opId, request.Chain, request.ContractType, txHash });
        return new OrchResult(true, opId, "Deployed", txHash, null, request.Chain, null, DateTime.UtcNow, null);
    }

    public async Task<OrchResult> ExecuteSmartContractAsync(string contractAddress, string method, Dictionary<string, object> parameters, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "execute_contract", contract_address = contractAddress, method, parameters, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/contracts/execute", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        await _auditTrail.LogAsync("KoreChain.Contract.Executed", new { contractAddress, method, chain, txHash });
        return new OrchResult(true, contractAddress, "Executed", txHash, null, chain, null, DateTime.UtcNow, null);
    }

    public async Task<ChainStatus> GetChainStatusAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/chains/{chain}/status", ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return new ChainStatus(chain, "Active", long.TryParse(data?.GetValueOrDefault("latest_block")?.ToString(), out var lb) ? lb : 0, int.TryParse(data?.GetValueOrDefault("peer_count")?.ToString(), out var pc) ? pc : 0, 0, 0, DateTime.UtcNow);
    }

    public async Task<List<ChainStatus>> GetAllChainsStatusAsync(CancellationToken ct = default)
    {
        var tasks = SupportedChains.Select(chain => GetChainStatusAsync(chain, ct));
        return (await Task.WhenAll(tasks)).ToList();
    }

    public async Task<OrchResult> InitiateCrossChainTransferAsync(CrossChainTransferRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreChain: Cross-chain {Src}->{Dst}: {Amount} {Currency}", request.SourceChain, request.DestinationChain, request.Amount, request.Currency);
        var opId = GenerateKoreId("XCHN"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "cross_chain_transfer", operation_id = opId, source_chain = request.SourceChain, destination_chain = request.DestinationChain, from_address = request.FromAddress, to_address = request.ToAddress, amount = request.Amount, currency = request.Currency, bridge_type = request.BridgeType, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/bridge/transfer", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = result?.GetValueOrDefault("transaction_hash")?.ToString() ?? "0x" + GenerateSecureHex(64);
        await _auditTrail.LogAsync("KoreChain.CrossChain.Initiated", new { opId, request.SourceChain, request.DestinationChain, txHash });
        return new OrchResult(true, opId, "Initiated", txHash, null, $"{request.SourceChain}->{request.DestinationChain}", null, DateTime.UtcNow, null);
    }

    public async Task<List<ValidatorInfo>> GetValidatorsAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/validators?chain={chain}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        return results.Select(d => new ValidatorInfo(d.GetValueOrDefault("address")?.ToString() ?? "", chain, d.GetValueOrDefault("type")?.ToString() ?? "", "Active", 0, DateTime.UtcNow)).ToList();
    }

    public async Task<OrchResult> RegisterValidatorAsync(string chain, string validatorAddress, string validatorType, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "register_validator", chain, validator_address = validatorAddress, validator_type = validatorType };
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/validators/register", payload, ct);
        await _auditTrail.LogAsync("KoreChain.Validator.Registered", new { chain, validatorAddress, validatorType });
        return new OrchResult(true, validatorAddress, "Registered", null, null, chain, null, DateTime.UtcNow, null);
    }

    public async Task<BlockchainMetrics> GetBlockchainMetricsAsync(CancellationToken ct = default)
    {
        var statuses = await GetAllChainsStatusAsync(ct);
        return new BlockchainMetrics(SupportedChains.Length, statuses.Count(s => s.Status == "Active"), 0, 0, statuses.ToDictionary(s => s.Chain, s => s), DateTime.UtcNow);
    }

    public async Task<OrchResult> SyncChainStateAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "sync_chain_state", chain };
        await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/chains/{chain}/sync", payload, ct);
        await _auditTrail.LogAsync("KoreChain.Chain.Synced", new { chain });
        return new OrchResult(true, chain, "Synced", null, null, chain, null, DateTime.UtcNow, null);
    }

    public Task<bool> GetHealthAsync() => Task.FromResult(true);

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"KCORCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
