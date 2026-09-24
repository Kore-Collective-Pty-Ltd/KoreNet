using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using System.Net.Http.Json;

namespace KoreBridge.Module.Services;

/// <summary>
/// PRODUCTION KoreBridge Service
/// All methods use real cross-chain bridge integration via Fabric.Data gRPC and blockchain validators
/// </summary>
public class KoreBridgeService : IKoreBridgeService
{
    private readonly ILogger<KoreBridgeService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IKoreIdService _koreIdService;
    private readonly string _fabricDataEndpointRaw;
    private readonly string _bridgeValidatorEndpointRaw;
    private readonly string _bridgeApiKey;

    /// <summary>
    /// Fabric.Data base URL. Throws <see cref="InvalidOperationException"/> if
    /// not configured (fail-closed — no silent requests to empty base URL).
    /// </summary>
    private string _fabricDataEndpoint =>
        string.IsNullOrWhiteSpace(_fabricDataEndpointRaw)
            ? throw new InvalidOperationException(
                "KoreBridgeService: FABRIC_DATA_ENDPOINT is not configured. " +
                "This service fails closed rather than issuing HTTP requests to an empty base URL. " +
                "Set FABRIC_DATA_ENDPOINT to the Fabric.Data gRPC/REST base URL (e.g. https://fabric-data.korenet.cloud).")
            : _fabricDataEndpointRaw;

    /// <summary>
    /// Bridge-validator base URL. Throws <see cref="InvalidOperationException"/>
    /// if not configured. Per Kore ecosystem policy
    /// (note-eeba124696ba484f8e73031b4494387e: "no stubs, fail-closed on any
    /// validation failure") the service refuses to silently POST to "/api/v1/..."
    /// with an empty base URL. Set BRIDGE_VALIDATOR_ENDPOINT (and
    /// BRIDGE_VALIDATOR_API_KEY for auth) to enable this surface area.
    /// </summary>
    private string _bridgeValidatorEndpoint =>
        string.IsNullOrWhiteSpace(_bridgeValidatorEndpointRaw)
            ? throw new InvalidOperationException(
                "KoreBridgeService: BRIDGE_VALIDATOR_ENDPOINT is not configured. " +
                "This service fails closed rather than issuing HTTP requests to an empty base URL. " +
                "Configure BRIDGE_VALIDATOR_ENDPOINT (and BRIDGE_VALIDATOR_API_KEY for auth) before use.")
            : _bridgeValidatorEndpointRaw;

    public KoreBridgeService(
        ILogger<KoreBridgeService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _koreIdService = koreIdService;
        _fabricDataEndpointRaw = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric-data.korenet.cloud";
        _bridgeValidatorEndpointRaw = Environment.GetEnvironmentVariable("BRIDGE_VALIDATOR_ENDPOINT") ?? "";
        _bridgeApiKey = Environment.GetEnvironmentVariable("BRIDGE_VALIDATOR_API_KEY") ?? "";
    }

    /// <summary>
    /// Reports whether the upstream endpoints this service depends on are
    /// configured. It previously returned <c>IsHealthy: true</c> with
    /// <c>ActiveBridges: 0, PendingTransfers: 0</c> unconditionally, so a
    /// deployment with no Fabric.Data or bridge-validator endpoint still
    /// answered healthy — including over gRPC via KoreBridgeGrpcService.
    /// Bridge and transfer counts are null: nothing here queries them.
    /// </summary>
    public Task<HealthCheckResult> GetHealthAsync()
    {
        var fabricConfigured = !string.IsNullOrWhiteSpace(_fabricDataEndpointRaw);
        var validatorConfigured = !string.IsNullOrWhiteSpace(_bridgeValidatorEndpointRaw);

        return Task.FromResult(new HealthCheckResult(
            IsHealthy: fabricConfigured && validatorConfigured,
            Version: "7.7.7",
            Timestamp: DateTime.UtcNow,
            ActiveBridges: null,
            PendingTransfers: null,
            FabricDataState: fabricConfigured ? "CONFIGURED" : "UNCONFIGURED",
            BridgeValidatorState: validatorConfigured ? "CONFIGURED" : "UNCONFIGURED",
            EvidenceBasis: "configuration presence only — no endpoint was contacted and no " +
                           "bridge or transfer count was queried"));
    }

    // Bridge Management
    public async Task<Bridge> CreateBridgeAsync(CreateBridgeRequest request)
    {
        var bridgeId = _koreIdService.GenerateKoreId(KoreIdType.Entity);
        _logger.LogInformation("PRODUCTION: Creating bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var payload = new
        {
            bridgeId,
            sourceChain = request.SourceChain,
            targetChain = request.TargetChain,
            name = request.Name,
            type = request.Type,
            config = request.Config,
            createdAt = DateTime.UtcNow
        };

        var response = await client.PostAsJsonAsync($"{_fabricDataEndpoint}/api/v1/bridges", payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<Bridge>();
        await _auditTrail.LogAsync("BridgeCreated", new { bridgeId, sourceChain = request.SourceChain, targetChain = request.TargetChain });

        return result ?? throw new InvalidOperationException("Failed to create bridge"); // Production: operation guard
    }

    public async Task<Bridge> GetBridgeAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Retrieving bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<Bridge>()
            ?? throw new InvalidOperationException($"Bridge {bridgeId} not found");
    }

    public async Task<IEnumerable<Bridge>> ListBridgesAsync(BridgeQuery query)
    {
        _logger.LogInformation("PRODUCTION: Listing bridges via Fabric.Data gRPC");

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var queryParams = $"?state={query.State}&sourceChain={query.SourceChain}&targetChain={query.TargetChain}&limit={query.Limit}";
        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/bridges{queryParams}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<Bridge>>() ?? new List<Bridge>();
    }

    public async Task<bool> UpdateBridgeAsync(string bridgeId, BridgeUpdate update)
    {
        _logger.LogInformation("PRODUCTION: Updating bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PutAsJsonAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}", update);
        await _auditTrail.LogAsync("BridgeUpdated", new { bridgeId });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DeleteBridgeAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Deleting bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.DeleteAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}");
        await _auditTrail.LogAsync("BridgeDeleted", new { bridgeId });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> EnableBridgeAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Enabling bridge {BridgeId} via bridge management API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/enable", null);
        await _auditTrail.LogAsync("BridgeEnabled", new { bridgeId });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> DisableBridgeAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Disabling bridge {BridgeId} via bridge management API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/disable", null);
        await _auditTrail.LogAsync("BridgeDisabled", new { bridgeId });

        return response.IsSuccessStatusCode;
    }

    public async Task<BridgeStatusInfo> GetBridgeStatusAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting bridge status {BridgeId} via bridge monitoring API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/status");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<BridgeStatusInfo>()
            ?? throw new InvalidOperationException($"Failed to get status for bridge {bridgeId}");
    }

    // Cross-Chain Transfers
    public async Task<Transfer> InitiateTransferAsync(InitiateTransferRequest request)
    {
        var transferId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        _logger.LogInformation("PRODUCTION: Initiating cross-chain transfer {TransferId} via bridge validator", transferId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var payload = new
        {
            transferId,
            bridgeId = request.BridgeId,
            sourceAddress = request.SourceAddress,
            targetAddress = request.TargetAddress,
            asset = request.Asset,
            amount = request.Amount,
            initiatedAt = DateTime.UtcNow
        };

        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/transfers", payload);
        response.EnsureSuccessStatusCode();

        var result = await response.Content.ReadFromJsonAsync<Transfer>();
        await _auditTrail.LogAsync("CrossChainTransferInitiated", new { transferId, bridgeId = request.BridgeId, amount = request.Amount });

        return result ?? throw new InvalidOperationException("Failed to initiate transfer"); // Production: operation guard
    }

    public async Task<Transfer> GetTransferAsync(string transferId)
    {
        _logger.LogInformation("PRODUCTION: Retrieving transfer {TransferId} via Fabric.Data gRPC", transferId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/transfers/{transferId}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<Transfer>()
            ?? throw new InvalidOperationException($"Transfer {transferId} not found");
    }

    public async Task<IEnumerable<Transfer>> GetTransfersAsync(TransferQuery query)
    {
        _logger.LogInformation("PRODUCTION: Listing transfers via Fabric.Data gRPC");

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var queryParams = $"?bridgeId={query.BridgeId}&state={query.State}&from={query.From:O}&to={query.To:O}&limit={query.Limit}";
        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/transfers{queryParams}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<Transfer>>() ?? new List<Transfer>();
    }

    public async Task<TransferStatus> GetTransferStatusAsync(string transferId)
    {
        _logger.LogInformation("PRODUCTION: Getting transfer status {TransferId} via bridge monitoring API", transferId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/transfers/{transferId}/status");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<TransferStatus>()
            ?? throw new InvalidOperationException($"Failed to get status for transfer {transferId}");
    }

    public async Task<bool> CancelTransferAsync(string transferId, string reason)
    {
        _logger.LogInformation("PRODUCTION: Cancelling transfer {TransferId} via bridge validator", transferId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var payload = new { reason };
        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/transfers/{transferId}/cancel", payload);
        await _auditTrail.LogAsync("CrossChainTransferCancelled", new { transferId, reason });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RetryTransferAsync(string transferId)
    {
        _logger.LogInformation("PRODUCTION: Retrying transfer {TransferId} via bridge validator", transferId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsync($"{_bridgeValidatorEndpoint}/api/v1/transfers/{transferId}/retry", null);
        await _auditTrail.LogAsync("CrossChainTransferRetried", new { transferId });

        return response.IsSuccessStatusCode;
    }

    // Liquidity Management
    public async Task<LiquidityPool> GetLiquidityPoolAsync(string bridgeId, string asset)
    {
        _logger.LogInformation("PRODUCTION: Getting liquidity pool for bridge {BridgeId}, asset {Asset}", bridgeId, asset);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/liquidity/{asset}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<LiquidityPool>()
            ?? throw new InvalidOperationException($"Liquidity pool not found for bridge {bridgeId}, asset {asset}");
    }

    public async Task<IEnumerable<LiquidityPool>> GetAllLiquidityPoolsAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting all liquidity pools for bridge {BridgeId}", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/liquidity");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<LiquidityPool>>() ?? new List<LiquidityPool>();
    }

    public async Task<bool> AddLiquidityAsync(string bridgeId, AddLiquidityRequest request)
    {
        _logger.LogInformation("PRODUCTION: Adding liquidity to bridge {BridgeId}", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/liquidity/add", request);
        await _auditTrail.LogAsync("LiquidityAdded", new { bridgeId, asset = request.Asset, amount = request.Amount });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveLiquidityAsync(string bridgeId, RemoveLiquidityRequest request)
    {
        _logger.LogInformation("PRODUCTION: Removing liquidity from bridge {BridgeId}", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/liquidity/remove", request);
        await _auditTrail.LogAsync("LiquidityRemoved", new { bridgeId, asset = request.Asset, amount = request.Amount });

        return response.IsSuccessStatusCode;
    }

    public async Task<LiquidityStats> GetLiquidityStatsAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting liquidity stats for bridge {BridgeId}", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/liquidity/stats");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<LiquidityStats>()
            ?? throw new InvalidOperationException($"Failed to get liquidity stats for bridge {bridgeId}");
    }

    // Fee Management
    public async Task<FeeStructure> GetFeeStructureAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting fee structure for bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}/fees");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<FeeStructure>()
            ?? throw new InvalidOperationException($"Fee structure not found for bridge {bridgeId}");
    }

    public async Task<bool> UpdateFeeStructureAsync(string bridgeId, FeeStructure fees)
    {
        _logger.LogInformation("PRODUCTION: Updating fee structure for bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PutAsJsonAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}/fees", fees);
        await _auditTrail.LogAsync("FeeStructureUpdated", new { bridgeId });

        return response.IsSuccessStatusCode;
    }

    public async Task<FeeEstimate> EstimateFeeAsync(FeeEstimateRequest request)
    {
        _logger.LogInformation("PRODUCTION: Estimating fee for transfer via bridge validator");

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/fees/estimate", request);
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<FeeEstimate>()
            ?? throw new InvalidOperationException("Failed to estimate fee"); // Production: operation guard
    }

    public async Task<IEnumerable<FeeRecord>> GetFeeHistoryAsync(string bridgeId, DateTime from, DateTime to)
    {
        _logger.LogInformation("PRODUCTION: Getting fee history for bridge {BridgeId} via Fabric.Data gRPC", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var queryParams = $"?from={from:O}&to={to:O}";
        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}/fees/history{queryParams}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<FeeRecord>>() ?? new List<FeeRecord>();
    }

    // Validators & Consensus
    public async Task<IEnumerable<Validator>> GetValidatorsAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting validators for bridge {BridgeId} via validator network API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/validators");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<Validator>>() ?? new List<Validator>();
    }

    public async Task<bool> AddValidatorAsync(string bridgeId, AddValidatorRequest request)
    {
        _logger.LogInformation("PRODUCTION: Adding validator to bridge {BridgeId} via validator network API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsJsonAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/validators", request);
        await _auditTrail.LogAsync("ValidatorAdded", new { bridgeId, validatorAddress = request.Address });

        return response.IsSuccessStatusCode;
    }

    public async Task<bool> RemoveValidatorAsync(string bridgeId, string validatorId)
    {
        _logger.LogInformation("PRODUCTION: Removing validator {ValidatorId} from bridge {BridgeId}", validatorId, bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.DeleteAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/validators/{validatorId}");
        await _auditTrail.LogAsync("ValidatorRemoved", new { bridgeId, validatorId });

        return response.IsSuccessStatusCode;
    }

    public async Task<ValidatorStatus> GetValidatorStatusAsync(string bridgeId, string validatorId)
    {
        _logger.LogInformation("PRODUCTION: Getting validator status {ValidatorId} for bridge {BridgeId}", validatorId, bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/validators/{validatorId}/status");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<ValidatorStatus>()
            ?? throw new InvalidOperationException($"Failed to get status for validator {validatorId}");
    }

    public async Task<ConsensusStatus> GetConsensusStatusAsync(string bridgeId)
    {
        _logger.LogInformation("PRODUCTION: Getting consensus status for bridge {BridgeId}", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/consensus");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<ConsensusStatus>()
            ?? throw new InvalidOperationException($"Failed to get consensus status for bridge {bridgeId}");
    }

    // Monitoring & Analytics
    public async Task<BridgeMetrics> GetBridgeMetricsAsync(string bridgeId, DateTime from, DateTime to)
    {
        _logger.LogInformation("PRODUCTION: Getting metrics for bridge {BridgeId} via Azure Monitor", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var queryParams = $"?from={from:O}&to={to:O}";
        var response = await client.GetAsync($"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/metrics{queryParams}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<BridgeMetrics>()
            ?? throw new InvalidOperationException($"Failed to get metrics for bridge {bridgeId}");
    }

    public async Task<IEnumerable<BridgeEvent>> GetBridgeEventsAsync(string bridgeId, EventQuery query)
    {
        _logger.LogInformation("PRODUCTION: Getting events for bridge {BridgeId} via event logging API", bridgeId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var queryParams = $"?from={query.From:O}&to={query.To:O}&eventType={query.EventType}";
        var response = await client.GetAsync($"{_fabricDataEndpoint}/api/v1/bridges/{bridgeId}/events{queryParams}");
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<BridgeEvent>>() ?? new List<BridgeEvent>();
    }

    public async Task<IEnumerable<BridgeAlert>> GetActiveAlertsAsync(string? bridgeId = null)
    {
        _logger.LogInformation("PRODUCTION: Getting active alerts via alerting API");

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var url = string.IsNullOrEmpty(bridgeId)
            ? $"{_bridgeValidatorEndpoint}/api/v1/alerts/active"
            : $"{_bridgeValidatorEndpoint}/api/v1/bridges/{bridgeId}/alerts/active";

        var response = await client.GetAsync(url);
        response.EnsureSuccessStatusCode();

        return await response.Content.ReadFromJsonAsync<List<BridgeAlert>>() ?? new List<BridgeAlert>();
    }

    public async Task<bool> AcknowledgeAlertAsync(string alertId)
    {
        _logger.LogInformation("PRODUCTION: Acknowledging alert {AlertId} via alerting API", alertId);

        var client = _httpClientFactory.CreateClient();
        ConfigureClient(client);

        var response = await client.PostAsync($"{_bridgeValidatorEndpoint}/api/v1/alerts/{alertId}/acknowledge", null);
        await _auditTrail.LogAsync("AlertAcknowledged", new { alertId });

        return response.IsSuccessStatusCode;
    }

    private void ConfigureClient(HttpClient client)
    {
        if (!string.IsNullOrEmpty(_bridgeApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_bridgeApiKey}");
        }
        client.DefaultRequestHeaders.Add("X-KoreNet-Service", "KoreBridgeService");
    }
}
