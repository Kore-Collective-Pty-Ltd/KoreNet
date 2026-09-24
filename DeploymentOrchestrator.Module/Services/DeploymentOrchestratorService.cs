using M1TokenDeployment.Module.Services;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace DeploymentOrchestrator.Module.Services;

public sealed class DeploymentOrchestratorService : IDeploymentOrchestratorService
{
    private static readonly JsonSerializerOptions PresetPlanSerializerOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    private static readonly JsonSerializerOptions AssetRegistrySerializerOptions = new()
    {
        PropertyNameCaseInsensitive = true
    };

    private readonly ILogger<DeploymentOrchestratorService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly IM1TokenDeploymentService _m1TokenDeploymentService;
    private readonly string _chainsBaseUrl;
    private readonly string _smartContractsBaseUrl;
    private readonly string _bridgesBaseUrl;
    private readonly string _tokensBaseUrl;
    private readonly string _presetPlanPath;
    private readonly string _assetRegistryPath;

    public DeploymentOrchestratorService(
        ILogger<DeploymentOrchestratorService> logger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        IM1TokenDeploymentService m1TokenDeploymentService)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _m1TokenDeploymentService = m1TokenDeploymentService;
        _chainsBaseUrl = configuration["DeploymentModules:ChainsBaseUrl"] ?? "http://chain-deployment:8080";
        _smartContractsBaseUrl = configuration["DeploymentModules:SmartContractsBaseUrl"] ?? "http://smart-contract-deployment:8080";
        _bridgesBaseUrl = configuration["DeploymentModules:BridgesBaseUrl"] ?? "http://bridge-deployment:8080";
        _tokensBaseUrl = configuration["DeploymentModules:TokensBaseUrl"] ?? "http://token-launch:8080";
        _presetPlanPath = ResolvePath(configuration["DeploymentPresets:PresetPlanPath"] ?? "Presets/korenet-deployment-preset.json");
        _assetRegistryPath = ResolvePath(configuration["DeploymentPresets:AssetRegistryPath"] ?? "Presets/asset-registry-reference.json");
    }

    public async Task<DeploymentPresetPlan> GeneratePresetPlanAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        if (!File.Exists(_presetPlanPath))
            throw new FileNotFoundException("Preset plan file was not found.", _presetPlanPath);

        await using var presetStream = File.OpenRead(_presetPlanPath);
        var preset = await JsonSerializer.DeserializeAsync<DeploymentPresetPlanDocument>(presetStream, PresetPlanSerializerOptions, ct)
            ?? throw new InvalidOperationException("Preset plan file could not be deserialized.");

        return new DeploymentPresetPlan(
            preset.RequestTemplate ?? new DeploymentOrchestrationRequest(),
            preset.FilesUsed ?? [],
            preset.UnresolvedFields ?? [],
            preset.Notes ?? [],
            DateTime.UtcNow);
    }

    public async Task<AssetRegistrySnapshot> GetAssetRegistryAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        if (!File.Exists(_assetRegistryPath))
            throw new FileNotFoundException("Asset registry file was not found.", _assetRegistryPath);

        await using var assetRegistryStream = File.OpenRead(_assetRegistryPath);
        var snapshot = await JsonSerializer.DeserializeAsync<AssetRegistrySnapshotDocument>(assetRegistryStream, AssetRegistrySerializerOptions, ct)
            ?? throw new InvalidOperationException("Asset registry file could not be deserialized.");

        return NormalizeSnapshot(snapshot);
    }

    public async Task<AssetRegistrySnapshot> SaveAssetRegistryAsync(AssetRegistrySnapshot snapshot, CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();

        var normalized = NormalizeSnapshot(snapshot);
        var payload = new AssetRegistrySnapshotDocument
        {
            Network = normalized.Network,
            Summary = normalized.Summary,
            Tokens = normalized.Tokens,
            Coins = normalized.Coins,
            Contracts = normalized.Contracts,
            Services = normalized.Services,
            PreferredSymbols = normalized.PreferredSymbols,
            SwiftReferences = normalized.SwiftReferences,
            SourceAnchors = normalized.SourceAnchors
        };

        var directory = Path.GetDirectoryName(_assetRegistryPath);
        if (!string.IsNullOrWhiteSpace(directory))
            Directory.CreateDirectory(directory);

        await using var output = File.Create(_assetRegistryPath);
        await JsonSerializer.SerializeAsync(output, payload, new JsonSerializerOptions(AssetRegistrySerializerOptions)
        {
            WriteIndented = true,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull
        }, ct);

        return normalized;
    }

    public async Task<AssetDeploymentPlan> BuildAssetDeploymentPlanAsync(AssetDeploymentSelectionRequest request, CancellationToken ct = default)
    {
        var preset = await GeneratePresetPlanAsync(ct);

        var requestedAssets = request.AssetSymbols
            .Where(static symbol => !string.IsNullOrWhiteSpace(symbol))
            .Select(static symbol => symbol.Trim())
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        var selectedTokens = new List<TokenDeploymentRequest>();
        var selectedCoins = new List<CoinDeploymentRequest>();
        var matchedRequestedAssets = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (var requestedAsset in requestedAssets)
        {
            var token = preset.RequestTemplate.Tokens.FirstOrDefault(token =>
                string.Equals(token.Symbol, requestedAsset, StringComparison.OrdinalIgnoreCase)
                || string.Equals(token.Name, requestedAsset, StringComparison.OrdinalIgnoreCase));

            if (token is not null)
            {
                selectedTokens.Add(token);
                matchedRequestedAssets.Add(requestedAsset);
                continue;
            }

            var coin = preset.RequestTemplate.Coins.FirstOrDefault(coin =>
                string.Equals(coin.Symbol, requestedAsset, StringComparison.OrdinalIgnoreCase)
                || string.Equals(coin.Name, requestedAsset, StringComparison.OrdinalIgnoreCase));

            if (coin is not null)
            {
                selectedCoins.Add(coin);
                matchedRequestedAssets.Add(requestedAsset);
            }
        }

        var selectedM1 = request.IncludeRelatedM1Deployments
            ? preset.RequestTemplate.M1Deployments
                .Where(m1 => requestedAssets.Contains(m1.TokenSymbol, StringComparer.OrdinalIgnoreCase)
                    || requestedAssets.Contains(m1.TokenName, StringComparer.OrdinalIgnoreCase))
                .ToList()
            : [];

        var selectedAssets = selectedTokens.Select(static token => token.Symbol)
            .Concat(selectedCoins.Select(static coin => coin.Symbol))
            .Concat(selectedM1.Select(static m1 => m1.TokenSymbol))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(static symbol => symbol, StringComparer.OrdinalIgnoreCase)
            .ToList();

        var missingAssets = requestedAssets
            .Except(matchedRequestedAssets, StringComparer.OrdinalIgnoreCase)
            .OrderBy(static symbol => symbol, StringComparer.OrdinalIgnoreCase)
            .ToList();

        var deploymentRequest = new DeploymentOrchestrationRequest
        {
            LickSignature = request.LickSignature,
            ContinueOnFailure = request.ContinueOnFailure,
            DeployChains = request.DeployChains,
            DeploySmartContracts = request.DeploySmartContracts,
            DeployBridges = request.DeployBridges,
            Tokens = selectedTokens,
            Coins = selectedCoins,
            M1Deployments = selectedM1
        };

        var notes = new List<string>();
        if (selectedAssets.Count == 0)
            notes.Add("No preset-backed assets matched the requested selection.");
        if (missingAssets.Count > 0)
            notes.Add($"Missing from preset plan: {string.Join(", ", missingAssets)}");
        if (selectedM1.Count == 0 && request.IncludeRelatedM1Deployments)
            notes.Add("No related M1 deployment templates matched the selected symbols.");
        if (matchedRequestedAssets.Count != selectedAssets.Count)
            notes.Add("Name-based matching was used for one or more selected assets whose registry label differs from the preset deployment symbol.");

        return new AssetDeploymentPlan(deploymentRequest, selectedAssets, missingAssets, notes, DateTime.UtcNow);
    }

    public async Task<DeploymentOrchestrationResponse> ExecuteAsync(DeploymentOrchestrationRequest request, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(request.LickSignature))
        {
            return new DeploymentOrchestrationResponse(
                false,
                CreateOperationId(),
                "validation-failed",
                DateTime.UtcNow,
                DateTime.UtcNow,
                [],
                CreateSummary([], request),
                "LickSignature is required.");
        }

        if (!HasWork(request))
        {
            return new DeploymentOrchestrationResponse(
                false,
                CreateOperationId(),
                "validation-failed",
                DateTime.UtcNow,
                DateTime.UtcNow,
                [],
                CreateSummary([], request),
                "No deployment work was requested.");
        }

        var operationId = CreateOperationId();
        var startedAt = DateTime.UtcNow;
        var steps = new List<DeploymentStepResult>();

        _logger.LogInformation("Starting deployment orchestration {OperationId}", operationId);

        try
        {
            if (request.DeployChains)
            {
                var step = await ExecuteStepAsync(
                    "chains",
                    () => PostWithoutBodyAsync(_chainsBaseUrl, $"/api/v1/chains/deploy-all?lickSignature={Uri.EscapeDataString(request.LickSignature)}", ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            if (request.DeploySmartContracts)
            {
                var step = await ExecuteStepAsync(
                    "smart-contracts",
                    () => PostWithoutBodyAsync(_smartContractsBaseUrl, $"/api/v1/smart-contracts/deploy-all?lickSignature={Uri.EscapeDataString(request.LickSignature)}", ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            if (request.DeployBridges)
            {
                var step = await ExecuteStepAsync(
                    "bridges",
                    () => PostWithoutBodyAsync(_bridgesBaseUrl, $"/api/v1/bridges/deploy-all?lickSignature={Uri.EscapeDataString(request.LickSignature)}", ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            foreach (var tokenRequest in request.Tokens)
            {
                var step = await ExecuteStepAsync(
                    $"token:{tokenRequest.Symbol}",
                    () => PostJsonAsync(_tokensBaseUrl, "/api/v1/tokens/deploy-multi-chain", new
                    {
                        tokenRequest.Name,
                        tokenRequest.Symbol,
                        tokenRequest.TotalSupply,
                        tokenRequest.Decimals,
                        tokenRequest.Chains,
                        tokenRequest.DeployerAddress,
                        tokenRequest.TokenType,
                        LickSignature = request.LickSignature
                    }, ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            foreach (var coinRequest in request.Coins)
            {
                var step = await ExecuteStepAsync(
                    $"coin:{coinRequest.Symbol}:{coinRequest.Chain}",
                    () => PostJsonAsync(_tokensBaseUrl, "/api/v1/tokens/coins/launch", new
                    {
                        coinRequest.Name,
                        coinRequest.Symbol,
                        coinRequest.TotalSupply,
                        coinRequest.Chain,
                        coinRequest.DeployerAddress,
                        coinRequest.ConsensusType,
                        coinRequest.GenesisConfig,
                        LickSignature = request.LickSignature
                    }, ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            foreach (var m1Request in request.M1Deployments)
            {
                var step = await ExecuteStepAsync(
                    $"m1:{m1Request.TokenSymbol}:{m1Request.Network}",
                    () => DeployM1Async(m1Request, request.LickSignature, ct),
                    ct);
                steps.Add(step);
                if (!step.Success && !request.ContinueOnFailure)
                    return CreateResponse(operationId, startedAt, steps, request, step.ErrorMessage);
            }

            return CreateResponse(operationId, startedAt, steps, request, null);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Deployment orchestration {OperationId} failed", operationId);
            return CreateResponse(operationId, startedAt, steps, request, ex.Message);
        }
    }

    public async Task<DeploymentOrchestratorHealthResult> GetHealthAsync(CancellationToken ct = default)
    {
        var services = new Dictionary<string, bool>
        {
            ["chains"] = await CheckHealthAsync(_chainsBaseUrl, ct),
            ["smartContracts"] = await CheckHealthAsync(_smartContractsBaseUrl, ct),
            ["bridges"] = await CheckHealthAsync(_bridgesBaseUrl, ct),
            ["tokens"] = await CheckHealthAsync(_tokensBaseUrl, ct),
            ["m1"] = (await _m1TokenDeploymentService.GetHealthAsync(ct)).IsHealthy
        };

        return new DeploymentOrchestratorHealthResult(services.Values.All(static healthy => healthy), services, DateTime.UtcNow);
    }

    private static bool HasWork(DeploymentOrchestrationRequest request)
    {
        return request.DeployChains
            || request.DeploySmartContracts
            || request.DeployBridges
            || request.Tokens.Count > 0
            || request.Coins.Count > 0
            || request.M1Deployments.Count > 0;
    }

    private static string CreateOperationId() => $"DEPLOY-ORCH-{DateTime.UtcNow:yyyyMMddHHmmssfff}";

    private static string ResolvePath(string path)
    {
        if (Path.IsPathRooted(path))
            return path;

        return Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, path));
    }

    private sealed class DeploymentPresetPlanDocument
    {
        public DeploymentOrchestrationRequest? RequestTemplate { get; init; }
        public List<string>? FilesUsed { get; init; }
        public List<string>? UnresolvedFields { get; init; }
        public List<string>? Notes { get; init; }
    }

    private sealed class AssetRegistrySnapshotDocument
    {
        public AssetRegistryNetwork? Network { get; init; }
        public AssetRegistrySummary? Summary { get; init; }
        public List<AssetRegistryToken>? Tokens { get; init; }
        public List<AssetRegistryCoin>? Coins { get; init; }
        public List<AssetRegistryContract>? Contracts { get; init; }
        public List<AssetRegistryService>? Services { get; init; }
        public List<AssetRegistryPreferredSymbol>? PreferredSymbols { get; init; }
        public List<SwiftReferenceEntry>? SwiftReferences { get; init; }
        public List<string>? SourceAnchors { get; init; }
    }

    private async Task<object> PostWithoutBodyAsync(string baseUrl, string relativePath, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient(nameof(DeploymentOrchestratorService));
        using var response = await client.PostAsync($"{baseUrl.TrimEnd('/')}{relativePath}", content: null, ct);
        return await ReadResponseAsync(response, ct);
    }

    private async Task<object> PostJsonAsync(string baseUrl, string relativePath, object payload, CancellationToken ct)
    {
        var client = _httpClientFactory.CreateClient(nameof(DeploymentOrchestratorService));
        using var response = await client.PostAsJsonAsync($"{baseUrl.TrimEnd('/')}{relativePath}", payload, ct);
        return await ReadResponseAsync(response, ct);
    }

    private async Task<object> DeployM1Async(M1ContractDeploymentRequest request, string lickSignature, CancellationToken ct)
    {
        var timestamp = request.LickTimestamp == 0
            ? DateTimeOffset.UtcNow.ToUnixTimeSeconds()
            : request.LickTimestamp;

        return await _m1TokenDeploymentService.DeployTokenContractAsync(
            new DeployContractRequest(
                request.TokenName,
                request.TokenSymbol,
                request.TotalSupply,
                request.Decimals,
                request.DeployerAddress,
                request.Network,
                request.RpcEndpoint,
                lickSignature,
                timestamp),
            ct);
    }

    private async Task<bool> CheckHealthAsync(string baseUrl, CancellationToken ct)
    {
        try
        {
            var client = _httpClientFactory.CreateClient(nameof(DeploymentOrchestratorService));
            using var response = await client.GetAsync($"{baseUrl.TrimEnd('/')}/health", ct);
            return response.IsSuccessStatusCode;
        }
        catch
        {
            return false;
        }
    }

    private static async Task<object> ReadResponseAsync(HttpResponseMessage response, CancellationToken ct)
    {
        var content = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
            throw new InvalidOperationException($"Downstream deployment call failed ({(int)response.StatusCode}): {content}");

        if (string.IsNullOrWhiteSpace(content))
            return new { status = "accepted" };

        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    private static Dictionary<string, object> CreateSummary(List<DeploymentStepResult> steps, DeploymentOrchestrationRequest request)
    {
        return new Dictionary<string, object>
        {
            ["requested"] = new Dictionary<string, object>
            {
                ["chains"] = request.DeployChains,
                ["smartContracts"] = request.DeploySmartContracts,
                ["bridges"] = request.DeployBridges,
                ["tokens"] = request.Tokens.Count,
                ["coins"] = request.Coins.Count,
                ["m1Deployments"] = request.M1Deployments.Count,
                ["continueOnFailure"] = request.ContinueOnFailure
            },
            ["completedSteps"] = steps.Count,
            ["successfulSteps"] = steps.Count(static step => step.Success),
            ["failedSteps"] = steps.Count(static step => !step.Success)
        };
    }

    private static DeploymentOrchestrationResponse CreateResponse(
        string operationId,
        DateTime startedAt,
        List<DeploymentStepResult> steps,
        DeploymentOrchestrationRequest request,
        string? errorMessage)
    {
        var completedAt = DateTime.UtcNow;
        var success = steps.Count > 0 && steps.All(static step => step.Success) && string.IsNullOrWhiteSpace(errorMessage);
        var hasFailures = steps.Any(static step => !step.Success) || !string.IsNullOrWhiteSpace(errorMessage);
        var status = success ? "completed" : hasFailures && steps.Any(static step => step.Success) ? "partial-failure" : "failed";

        return new DeploymentOrchestrationResponse(
            success,
            operationId,
            status,
            startedAt,
            completedAt,
            steps,
            CreateSummary(steps, request),
            errorMessage);
    }

    private static async Task<DeploymentStepResult> ExecuteStepAsync(string stepName, Func<Task<object>> action, CancellationToken ct)
    {
        var startedAt = DateTime.UtcNow;
        try
        {
            ct.ThrowIfCancellationRequested();
            var result = await action();
            return new DeploymentStepResult(stepName, true, "completed", startedAt, DateTime.UtcNow, result, null);
        }
        catch (Exception ex)
        {
            return new DeploymentStepResult(stepName, false, "failed", startedAt, DateTime.UtcNow, null, ex.Message);
        }
    }

    private static AssetRegistrySnapshot NormalizeSnapshot(AssetRegistrySnapshotDocument snapshot)
    {
        var network = snapshot.Network ?? new AssetRegistryNetwork("KoreChain", 7777, "https://rpc.korenet.cloud", "https://explorer.korenet.cloud", 7778, "https://testnet-rpc.korenet.cloud");
        var tokens = snapshot.Tokens ?? [];
        var coins = snapshot.Coins ?? [];
        var contracts = snapshot.Contracts ?? [];
        var services = snapshot.Services ?? [];
        var preferredSymbols = snapshot.PreferredSymbols ?? [];
        var swiftReferences = snapshot.SwiftReferences ?? [];
        var sourceAnchors = snapshot.SourceAnchors ?? [];
        var allRegistered = tokens.All(static token => string.Equals(token.RegistrationStatus, "REGISTERED", StringComparison.OrdinalIgnoreCase) || string.Equals(token.RegistrationStatus, "ACTIVE-IN-CODE", StringComparison.OrdinalIgnoreCase))
            && contracts.All(static contract => string.Equals(contract.RegistrationStatus, "REGISTERED", StringComparison.OrdinalIgnoreCase) || string.Equals(contract.RegistrationStatus, "ACTIVE-IN-CODE", StringComparison.OrdinalIgnoreCase))
            && services.All(static service => string.Equals(service.RegistrationStatus, "REGISTERED", StringComparison.OrdinalIgnoreCase))
            && coins.All(static coin => !string.IsNullOrWhiteSpace(coin.AddressStatus));

        return new AssetRegistrySnapshot(
            network,
            new AssetRegistrySummary(tokens.Count, coins.Count, contracts.Count, services.Count, swiftReferences.Count, allRegistered),
            tokens,
            coins,
            contracts,
            services,
            preferredSymbols,
            swiftReferences,
            sourceAnchors,
            DateTime.UtcNow);
    }

    private static AssetRegistrySnapshot NormalizeSnapshot(AssetRegistrySnapshot snapshot)
    {
        return NormalizeSnapshot(new AssetRegistrySnapshotDocument
        {
            Network = snapshot.Network,
            Summary = snapshot.Summary,
            Tokens = snapshot.Tokens,
            Coins = snapshot.Coins,
            Contracts = snapshot.Contracts,
            Services = snapshot.Services,
            PreferredSymbols = snapshot.PreferredSymbols,
            SwiftReferences = snapshot.SwiftReferences,
            SourceAnchors = snapshot.SourceAnchors
        });
    }
}