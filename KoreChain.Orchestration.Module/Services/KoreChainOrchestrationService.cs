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

    private const string UpstreamBasis = "Field read verbatim from the KoreChain API response; null where the upstream omitted it";

    /// <summary>
    /// Reads a field from the upstream response. Returns null rather than substituting a value:
    /// a locally generated transaction hash would be indistinguishable from a real one.
    /// </summary>
    private static string? Upstream(Dictionary<string, object>? result, string key)
    {
        var value = result?.GetValueOrDefault(key)?.ToString();
        return string.IsNullOrWhiteSpace(value) ? null : value;
    }

    public async Task<OrchResult> SubmitTransactionAsync(ChainTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreChain: Submitting {TxType} on {Chain}: {Amount} {Currency}", request.TransactionType, request.Chain, request.Amount, request.Currency);
        var opId = GenerateKoreId("KCTX"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "submit_transaction", operation_id = opId, chain = request.Chain, from_address = request.FromAddress, to_address = request.ToAddress, amount = request.Amount, currency = request.Currency, transaction_type = request.TransactionType, parameters = request.Parameters, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/transactions/submit", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = Upstream(result, "transaction_hash");
        var status = Upstream(result, "status");
        var persistPayload = new { entity_type = "korechain_transaction", entity_id = opId, data = new { operation_id = opId, chain = request.Chain, tx_hash = txHash, status, created_at = DateTime.UtcNow.ToString("O") } };
        await _httpClient.PostAsJsonAsync($"{_fabricApiEndpoint}/entities", persistPayload, ct);
        await _auditTrail.LogAsync("KoreChain.Transaction.Submitted", new { opId, request.Chain, txHash, status, request.Amount });
        return new OrchResult(true, opId, status, txHash, Upstream(result, "block_number"), request.Chain, ComputeLickSignature($"{opId}|{txHash}"), DateTime.UtcNow, null, UpstreamBasis);
    }

    public async Task<OrchResult> ValidateTransactionAsync(string txHash, string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/transactions/validate?tx_hash={txHash}&chain={chain}", ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        // A 2xx means the validator answered, not that the transaction is valid. Only the body says that.
        var validatedField = Upstream(result, "validated") ?? Upstream(result, "confirmed") ?? Upstream(result, "is_valid");
        var validated = bool.TryParse(validatedField, out var parsed) && parsed;
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.Transaction.Validated", new { txHash, chain, validated, status });
        return new OrchResult(validated, txHash, status, txHash, Upstream(result, "block_number"), chain, null, DateTime.UtcNow,
            validated ? null : "Upstream did not report the transaction as validated",
            "Validation flag read from the KoreChain validate response body, not from the HTTP status code");
    }

    public async Task<OrchResult> AnchorOnChainAsync(string entityId, string entityType, string chain, string proofHash, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "anchor", entity_id = entityId, entity_type = entityType, chain, proof_hash = proofHash };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/anchor", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = Upstream(result, "transaction_hash");
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.Anchored", new { entityId, entityType, chain, proofHash, txHash, status });
        return new OrchResult(true, entityId, status, txHash, Upstream(result, "block_number"), chain, null, DateTime.UtcNow, null, UpstreamBasis);
    }

    public async Task<OrchResult> DeploySmartContractAsync(SmartContractDeployRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreChain: Deploying {ContractType} on {Chain}", request.ContractType, request.Chain);
        var opId = GenerateKoreId("SCDEP"); await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "deploy_contract", operation_id = opId, chain = request.Chain, contract_type = request.ContractType, bytecode = request.ByteCode, constructor_args = request.ConstructorArgs, deployer_address = request.DeployerAddress, lick_signature = request.LickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/contracts/deploy", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = Upstream(result, "transaction_hash");
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.Contract.Deployed", new { opId, request.Chain, request.ContractType, txHash, status });
        return new OrchResult(true, opId, status, txHash, Upstream(result, "block_number"), request.Chain, null, DateTime.UtcNow, null, UpstreamBasis);
    }

    public async Task<OrchResult> ExecuteSmartContractAsync(string contractAddress, string method, Dictionary<string, object> parameters, string chain, string lickSignature, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "execute_contract", contract_address = contractAddress, method, parameters, chain, lick_signature = lickSignature };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/contracts/execute", payload, ct);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        var txHash = Upstream(result, "transaction_hash");
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.Contract.Executed", new { contractAddress, method, chain, txHash, status });
        return new OrchResult(true, contractAddress, status, txHash, Upstream(result, "block_number"), chain, null, DateTime.UtcNow, null, UpstreamBasis);
    }

    public async Task<ChainStatus> GetChainStatusAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/chains/{chain}/status", ct);
        response.EnsureSuccessStatusCode();
        var data = await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct);
        return new ChainStatus(
            chain,
            Upstream(data, "status"),
            long.TryParse(Upstream(data, "latest_block"), out var lb) ? lb : null,
            int.TryParse(Upstream(data, "peer_count"), out var pc) ? pc : null,
            decimal.TryParse(Upstream(data, "gas_price"), out var gp) ? gp : null,
            int.TryParse(Upstream(data, "pending_transactions"), out var pt) ? pt : null,
            DateTime.UtcNow,
            UpstreamBasis);
    }

    public async Task<List<ChainStatus>> GetAllChainsStatusAsync(CancellationToken ct = default)
    {
        // One unreachable chain must not erase the others, and it must not be reported as healthy.
        var tasks = SupportedChains.Select(async chain =>
        {
            try
            {
                return await GetChainStatusAsync(chain, ct);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreChain: chain status unavailable for {Chain}", chain);
                return new ChainStatus(chain, null, null, null, null, null, DateTime.UtcNow,
                    $"Upstream status call failed: {ex.GetType().Name}; no chain state was read");
            }
        });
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
        var txHash = Upstream(result, "transaction_hash");
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.CrossChain.Initiated", new { opId, request.SourceChain, request.DestinationChain, txHash, status });
        return new OrchResult(true, opId, status, txHash, Upstream(result, "block_number"), $"{request.SourceChain}->{request.DestinationChain}", null, DateTime.UtcNow, null, UpstreamBasis);
    }

    public async Task<List<ValidatorInfo>> GetValidatorsAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var response = await _httpClient.GetAsync($"{_koreChainEndpoint}/validators?chain={chain}", ct);
        response.EnsureSuccessStatusCode();
        var results = await response.Content.ReadFromJsonAsync<List<Dictionary<string, object>>>(cancellationToken: ct) ?? new();
        // Validator status and stake come from the registry or not at all - an "Active" default
        // would assert a quorum member that was never confirmed.
        return results.Select(d => new ValidatorInfo(
            Upstream(d, "address") ?? string.Empty,
            chain,
            Upstream(d, "type"),
            Upstream(d, "status"),
            long.TryParse(Upstream(d, "staked_amount"), out var stake) ? stake : null,
            DateTime.TryParse(Upstream(d, "registered_at"), out var registered) ? registered : null,
            UpstreamBasis)).ToList();
    }

    public async Task<OrchResult> RegisterValidatorAsync(string chain, string validatorAddress, string validatorType, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "register_validator", chain, validator_address = validatorAddress, validator_type = validatorType };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/validators/register", payload, ct);
        // Registration was previously reported as succeeded even on an upstream 5xx.
        var accepted = response.IsSuccessStatusCode;
        var result = accepted ? await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) : null;
        var status = Upstream(result, "status");
        await _auditTrail.LogAsync("KoreChain.Validator.Registered", new { chain, validatorAddress, validatorType, accepted, upstreamStatus = (int)response.StatusCode });
        return new OrchResult(accepted, validatorAddress, status, Upstream(result, "transaction_hash"), null, chain, null, DateTime.UtcNow,
            accepted ? null : $"Validator registry returned {(int)response.StatusCode}",
            "Accepted flag is the upstream HTTP result of the registry call; status is read from its body");
    }

    public async Task<BlockchainMetrics> GetBlockchainMetricsAsync(CancellationToken ct = default)
    {
        var statuses = await GetAllChainsStatusAsync(ct);
        // Transaction count and TVL have no source in this module, so they stay null rather than 0.
        return new BlockchainMetrics(
            SupportedChains.Length,
            statuses.Count(s => s.Status is not null),
            null,
            null,
            statuses.ToDictionary(s => s.Chain, s => s),
            DateTime.UtcNow,
            "DeclaredChains is the configured chain list; ReachableChains counts chains whose status call returned a status. Totals are unavailable from this module");
    }

    public async Task<OrchResult> SyncChainStateAsync(string chain, CancellationToken ct = default)
    {
        await AddLickAuthHeaders(_httpClient);
        var payload = new { operation = "sync_chain_state", chain };
        var response = await _httpClient.PostAsJsonAsync($"{_koreChainEndpoint}/chains/{chain}/sync", payload, ct);
        var accepted = response.IsSuccessStatusCode;
        var result = accepted ? await response.Content.ReadFromJsonAsync<Dictionary<string, object>>(cancellationToken: ct) : null;
        await _auditTrail.LogAsync("KoreChain.Chain.Synced", new { chain, accepted, upstreamStatus = (int)response.StatusCode });
        return new OrchResult(accepted, chain, Upstream(result, "status"), null, null, chain, null, DateTime.UtcNow,
            accepted ? null : $"Chain sync endpoint returned {(int)response.StatusCode}",
            "Accepted flag is the upstream HTTP result of the sync call; status is read from its body");
    }

    /// <summary>
    /// Liveness of this module's dependency, not of the chains. Probes the configured KoreChain
    /// endpoint rather than answering true unconditionally.
    /// </summary>
    public async Task<bool> GetHealthAsync()
    {
        try
        {
            await AddLickAuthHeaders(_httpClient);
            using var probe = new HttpRequestMessage(HttpMethod.Get, $"{_koreChainEndpoint}/chains/status");
            using var cts = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            var response = await _httpClient.SendAsync(probe, cts.Token);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreChain: upstream health probe failed");
            return false;
        }
    }

    private string GenerateKoreId(string prefix) => $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{GenerateSecureHex(8)}";
    private static string GenerateSecureHex(int len) { var b = new byte[len / 2 + 1]; using var rng = RandomNumberGenerator.Create(); rng.GetBytes(b); return Convert.ToHexString(b)[..len].ToLowerInvariant(); }
    private string ComputeLickSignature(string msg) { var s = _configuration["LICK:HmacSecret"] ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? throw new InvalidOperationException("LICK HMAC secret not configured. Set LICK:HmacSecret in configuration or KORE_LICK_HMAC_KEY environment variable."); using var h = new HMACSHA256(Encoding.UTF8.GetBytes(s)); return Convert.ToHexString(h.ComputeHash(Encoding.UTF8.GetBytes(msg))).ToLowerInvariant(); }
    private static string ComputeSha256Hash(string rawData) { var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(rawData)); return Convert.ToHexString(bytes).ToLowerInvariant(); }
    private Task AddLickAuthHeaders(HttpClient c) { var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString(); var sig = ComputeLickSignature($"\n{ts}"); c.DefaultRequestHeaders.Remove("x-lick-ts"); c.DefaultRequestHeaders.Remove("x-lick-sig"); c.DefaultRequestHeaders.Remove("x-sentinel-trace"); c.DefaultRequestHeaders.Add("x-lick-ts", ts); c.DefaultRequestHeaders.Add("x-lick-sig", sig); c.DefaultRequestHeaders.Add("x-sentinel-trace", $"KCORCH-{DateTime.UtcNow:yyyyMMddHHmmssffff}"); return Task.CompletedTask; }
    public void Dispose() => _grpcChannel?.Dispose();
}
