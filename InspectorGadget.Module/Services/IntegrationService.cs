using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Common.Fabric.Messaging;
using InspectorGadget.Module.Models;

namespace InspectorGadget.Module.Services;

public class IntegrationService : IIntegrationService
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<IntegrationService> _logger;
    private readonly string _apiBase;
    private readonly string _benjiiBase;
    private readonly IMessageBus _messageBus;
    private static readonly Regex SafePathSegment = new(@"^[a-zA-Z0-9_\-\.]+$", RegexOptions.Compiled);

    public IntegrationService(HttpClient httpClient, ILogger<IntegrationService> logger, IConfiguration configuration,
        IMessageBus messageBus)
    {
        _httpClient = httpClient;
        _logger = logger;
        _messageBus = messageBus;
        _apiBase = configuration["Sentinel:KoreNetApiEndpoint"] ?? "https://api.korenet.cloud";
        _benjiiBase = (configuration["Benjii:ControlPlaneEndpoint"] ?? "https://benjii-prime.korenet.cloud").TrimEnd('/');
    }

    private static string SanitizePathSegment(string input)
    {
        if (string.IsNullOrWhiteSpace(input) || !SafePathSegment.IsMatch(input))
            throw new ArgumentException("Invalid integration path segment.", nameof(input));
        return input;
    }

    public async Task<SentinelStatusResult> GetSentinelStatusAsync(SentinelStatusRequest request)
    {
        var operationId = $"SENTINEL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Sentinel status check {OperationId}", operationId);

        var result = new SentinelStatusResult
        {
            Success = true,
            OperationId = operationId,
            Status = "operational"
        };

        var koreAiTask = CallServiceAsync($"{_apiBase}/sentinel/koreai/status");
        var modelRouterTask = CallServiceAsync($"{_apiBase}/sentinel/model-router/status");
        var soraTask = CallServiceAsync($"{_apiBase}/sentinel/sora/status");
        var dalleTask = CallServiceAsync($"{_apiBase}/sentinel/dalle/status");

        await Task.WhenAll(koreAiTask, modelRouterTask, soraTask, dalleTask);

        result.KoreAIStatus = await DeserializeStatusAsync(await koreAiTask, "KoreAI");
        result.ModelRouterStatus = await DeserializeStatusAsync(await modelRouterTask, "ModelRouter");
        result.SoraStatus = await DeserializeStatusAsync(await soraTask, "Sora");
        result.DalleStatus = await DeserializeStatusAsync(await dalleTask, "DALL-E");
        result.Success = new[] { result.KoreAIStatus, result.ModelRouterStatus, result.SoraStatus, result.DalleStatus }
            .All(IsHealthyStatus);
        result.Status = result.Success ? "operational" : "degraded";

        if (request.Modules.Length > 0)
        {
            var moduleTasks = request.Modules.Select(async m =>
            {
                var resp = await CallServiceAsync($"{_apiBase}/sentinel/module/{SanitizePathSegment(m)}/health");
                return new SentinelModuleHealth
                {
                    ModuleName = m,
                    Status = await DeserializeStatusAsync(resp, m),
                    Latency = await ExtractLatencyAsync(resp),
                    Version = "7.7.7"
                };
            });
            result.ModuleHealth = (await Task.WhenAll(moduleTasks)).ToList();
            result.Success &= result.ModuleHealth.All(module => IsHealthyStatus(module.Status));
            result.Status = result.Success ? "operational" : "degraded";
        }

        if (request.IncludeAIMetrics)
        {
            var metricsResp = await CallServiceAsync($"{_apiBase}/sentinel/ai/metrics");
            result.AIMetrics = await DeserializeRequiredAsync<SentinelAIMetrics>(metricsResp);
        }

        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<KoreMeshStatusResult> GetKoreMeshStatusAsync(KoreMeshStatusRequest request)
    {
        var operationId = $"KOREMESH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("KoreMesh status check {OperationId}", operationId);

        var meshStatusTask = CallServiceAsync($"{_apiBase}/koremesh/status");
        var investecTask = CallServiceAsync($"{_apiBase}/koremesh/investec-hub/status");

        await Task.WhenAll(meshStatusTask, investecTask);

        var result = new KoreMeshStatusResult
        {
            Success = true,
            OperationId = operationId,
            MeshStatus = await DeserializeStatusAsync(await meshStatusTask, "KoreMesh"),
            InvestecHubStatus = await DeserializeStatusAsync(await investecTask, "InvestecHub")
        };

        if (request.NodeIds.Length > 0)
        {
            var nodeTasks = request.NodeIds.Select(async id =>
            {
                var resp = await CallServiceAsync($"{_apiBase}/koremesh/node/{SanitizePathSegment(id)}");
                return await DeserializeRequiredAsync<MeshNode>(resp);
            });
            result.Nodes = (await Task.WhenAll(nodeTasks)).ToList();
        }
        else
        {
            var nodesResp = await CallServiceAsync($"{_apiBase}/koremesh/nodes");
            result.Nodes = await DeserializeRequiredAsync<List<MeshNode>>(nodesResp);
        }

        result.TotalNodes = result.Nodes.Count;
        result.ActiveNodes = result.Nodes.Count(n => n.Status == "active" || n.Status == "operational");

        if (request.IncludeTopology)
        {
            var topoResp = await CallServiceAsync($"{_apiBase}/koremesh/topology");
            result.Topology = await DeserializeRequiredAsync<MeshTopology>(topoResp);
        }

        if (request.IncludeLiquidity)
        {
            var liqResp = await CallServiceAsync($"{_apiBase}/koremesh/liquidity");
            result.Liquidity = await DeserializeRequiredAsync<MeshLiquidity>(liqResp);
        }

        result.Success = IsHealthyStatus(result.MeshStatus) && IsHealthyStatus(result.InvestecHubStatus) &&
            result.Nodes.All(node => IsHealthyStatus(node.Status));
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<QuantumSatelliteMeshResult> GetQuantumSatelliteMeshStatusAsync(QuantumSatelliteMeshRequest request)
    {
        var operationId = $"QSAT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("QuantumSatelliteMesh status check {OperationId}", operationId);

        var meshTask = CallServiceAsync($"{_apiBase}/quantum-satellite-mesh/status");
        var encTask = CallServiceAsync($"{_apiBase}/quantum-satellite-mesh/encryption/{SanitizePathSegment(request.EncryptionMode)}");

        await Task.WhenAll(meshTask, encTask);

        var result = new QuantumSatelliteMeshResult
        {
            Success = true,
            OperationId = operationId,
            MeshStatus = await DeserializeStatusAsync(await meshTask, "QuantumSatelliteMesh"),
            EncryptionStatus = await DeserializeStatusAsync(await encTask, request.EncryptionMode)
        };

        if (request.SatelliteIds.Length > 0)
        {
            var satTasks = request.SatelliteIds.Select(async id =>
            {
                var resp = await CallServiceAsync($"{_apiBase}/quantum-satellite-mesh/satellite/{SanitizePathSegment(id)}");
                return await DeserializeRequiredAsync<SatelliteNode>(resp);
            });
            result.Satellites = (await Task.WhenAll(satTasks)).ToList();
        }
        else
        {
            var satsResp = await CallServiceAsync($"{_apiBase}/quantum-satellite-mesh/satellites");
            result.Satellites = await DeserializeRequiredAsync<List<SatelliteNode>>(satsResp);
        }

        result.TotalSatellites = result.Satellites.Count;
        result.ActiveSatellites = result.Satellites.Count(s => s.Status == "active" || s.Status == "operational");

        if (request.IncludeQuantumChannels)
        {
            var chResp = await CallServiceAsync($"{_apiBase}/quantum-satellite-mesh/quantum-channels");
            result.QuantumChannels = await DeserializeRequiredAsync<QuantumChannelStatus>(chResp);
        }

        result.Success = IsHealthyStatus(result.MeshStatus) && IsHealthyStatus(result.EncryptionStatus) &&
            result.Satellites.All(satellite => IsHealthyStatus(satellite.Status));
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<MASSStatusResult> GetMASSStatusAsync(MASSStatusRequest request)
    {
        var operationId = $"MASS-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("MASS status check {OperationId} mode={Mode}", operationId, request.OperationMode);

        var statusResp = await CallServiceAsync($"{_apiBase}/mass/status?mode={Uri.EscapeDataString(request.OperationMode)}");

        var result = new MASSStatusResult
        {
            Success = true,
            OperationId = operationId,
            Status = await DeserializeStatusAsync(statusResp, "MASS"),
            OperationMode = request.OperationMode
        };

        if (request.Targets.Length > 0)
        {
            var streamTasks = request.Targets.Select(async t =>
            {
                var resp = await CallServiceAsync($"{_apiBase}/mass/stream/{SanitizePathSegment(t)}");
                return await DeserializeRequiredAsync<MASSStream>(resp);
            });
            result.Streams = (await Task.WhenAll(streamTasks)).ToList();
        }

        result.ActiveStreams = result.Streams.Count(s => s.Status == "active");

        if (request.IncludeAnalytics)
        {
            var analyticsResp = await CallServiceAsync($"{_apiBase}/mass/analytics");
            result.Analytics = await DeserializeRequiredAsync<MASSAnalytics>(analyticsResp);
        }

        result.Success = IsHealthyStatus(result.Status) && result.Streams.All(stream => IsHealthyStatus(stream.Status));
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<BenhiiStatusResult> GetBenhiiStatusAsync(BenhiiStatusRequest request)
    {
        var operationId = $"BENHII-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Benhii command {OperationId} cmd={Command}", operationId, request.Command);

        using var body = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        var (resp, succeeded) = await CallServicePostAsync($"{_apiBase}/benhii/execute", body);

        var result = await DeserializeRequiredAsync<BenhiiStatusResult>(resp);
        result.OperationId = operationId;
        result.Success &= succeeded;
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<AdmiralTogoResult> ExecuteAdmiralTogoAsync(AdmiralTogoRequest request)
    {
        var operationId = $"ADMTOGO-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Admiral Togo mission {OperationId} strategy={Strategy}", operationId, request.Strategy);

        using var body = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        var (resp, succeeded) = await CallServicePostAsync($"{_apiBase}/admiral-togo/execute", body);

        var result = await DeserializeRequiredAsync<AdmiralTogoResult>(resp);
        result.OperationId = operationId;
        result.Success &= succeeded;
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<CaptainBentonResult> ExecuteCaptainBentonAsync(CaptainBentonRequest request)
    {
        var operationId = $"CPTBENTON-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Captain Benton op {OperationId} mode={TacticalMode}", operationId, request.TacticalMode);

        using var body = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        var (resp, succeeded) = await CallServicePostAsync($"{_apiBase}/captain-benton/execute", body);

        var result = await DeserializeRequiredAsync<CaptainBentonResult>(resp);
        result.OperationId = operationId;
        result.Success &= succeeded;
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    public async Task<KingKongResult> ExecuteKingKongAsync(KingKongRequest request)
    {
        var operationId = $"KINGKONG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("King Kong cmd {OperationId} power={PowerLevel}", operationId, request.PowerLevel);

        using var body = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        var (resp, succeeded) = await CallServicePostAsync($"{_apiBase}/king-kong/execute", body);

        var result = await DeserializeRequiredAsync<KingKongResult>(resp);
        result.OperationId = operationId;
        result.Success &= succeeded;
        result.Timestamp = DateTime.UtcNow;
        return result;
    }



    public async Task<GeneralBenjiiResult> ExecuteGeneralBenjiiAsync(GeneralBenjiiRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.Directive))
            throw new ArgumentException("A planning objective is required.", nameof(request));
        if (request.Divisions is null || request.Parameters is null || request.Divisions.Length > 0 || request.Parameters.Count > 0)
            throw new ArgumentException("Legacy division commands and parameters are not supported by the planning adapter.", nameof(request));
        if (request.CorrelationId is not null && !Guid.TryParse(request.CorrelationId, out _))
            throw new ArgumentException("A UUID correlation ID is required.", nameof(request));
        var correlationId = request.CorrelationId ?? Guid.NewGuid().ToString();
        using var body = new StringContent(JsonSerializer.Serialize(new
        {
            objective = request.Directive,
            correlation_id = correlationId,
            steps = Array.Empty<object>()
        }), Encoding.UTF8, "application/json");
        var (response, _) = await CallServicePostAsync($"{_benjiiBase}/api/v1/prime/orchestrate", body, correlationId);
        try
        {
            using var document = JsonDocument.Parse(response);
            var root = document.RootElement;
            if (root.ValueKind != JsonValueKind.Object ||
                !root.TryGetProperty("mode", out var mode) || mode.ValueKind != JsonValueKind.String || mode.GetString() != "SHADOW" ||
                !root.TryGetProperty("planId", out var planId) || planId.ValueKind != JsonValueKind.String || string.IsNullOrWhiteSpace(planId.GetString()) ||
                !root.TryGetProperty("plan", out var plan) || plan.ValueKind != JsonValueKind.Array ||
                !root.TryGetProperty("correlationId", out var returnedCorrelation) || returnedCorrelation.ValueKind != JsonValueKind.String || returnedCorrelation.GetString() != correlationId)
                throw new JsonException("Invalid planning evidence");
            return new GeneralBenjiiResult
            {
                Success = true,
                OperationId = planId.GetString()!,
                Status = "planned",
                CommandStatus = "SHADOW_PLAN_ONLY",
                StrategicAssessment = request.Directive,
                OverallReadiness = null,
                PlanEvidence = root.Clone(),
                CommandReport = new Dictionary<string, string>
                {
                    ["mode"] = "SHADOW",
                    ["correlationId"] = correlationId,
                    ["execution"] = "NOT_EXECUTED"
                },
                Timestamp = DateTime.UtcNow
            };
        }
        catch (JsonException)
        {
            throw await FailureAsync("INVALID_BENJII_PLAN_RESPONSE", "benjii-prime-plan", correlationId);
        }
    }

    public async Task<BenjiiIntegrationStatusResponse> GetBenjiiIntegrationStatusAsync(string correlationId)
    {
        if (!Guid.TryParse(correlationId, out _))
            throw new ArgumentException("A UUID correlation ID is required.", nameof(correlationId));
        var sources = new[]
        {
            (Name: "prime", Path: "/api/v1/prime/status"),
            (Name: "vectorMesh", Path: "/api/v1/mesh/stats"),
            (Name: "awareness", Path: "/api/v1/presence"),
            (Name: "bindings", Path: "/api/v1/controlplane/bindings")
        };
        var observations = await Task.WhenAll(sources.Select(async source =>
        {
            var endpoint = $"{_benjiiBase}{source.Path}";
            try
            {
                using var request = new HttpRequestMessage(HttpMethod.Get, endpoint);
                var json = await SendAsync(request, correlationId);
                using var document = JsonDocument.Parse(json);
                if (document.RootElement.ValueKind != JsonValueKind.Object || !document.RootElement.EnumerateObject().Any())
                    throw new JsonException();
                return new BenjiiComponentResponse(source.Name, "OBSERVED", document.RootElement.Clone(), endpoint);
            }
            catch (JsonException)
            {
                await FailureAsync("INVALID_BENJII_STATUS_RESPONSE", source.Name, correlationId);
                return new BenjiiComponentResponse(source.Name, "UNAVAILABLE", null, endpoint);
            }
            catch (InvalidOperationException)
            {
                return new BenjiiComponentResponse(source.Name, "UNAVAILABLE", null, endpoint);
            }
        }));
        return new BenjiiIntegrationStatusResponse(correlationId,
            observations.All(observation => observation.State == "OBSERVED") ? "OBSERVED" : "INCOMPLETE",
            observations, "NOT_VERIFIED", DateTimeOffset.UtcNow);
    }

    public async Task<HachikoResult> ExecuteHachikoAsync(HachikoRequest request)
    {
        var operationId = $"HACHIKO-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Hachiko cmd {OperationId} mode={LoyaltyMode}", operationId, request.LoyaltyMode);

        using var body = new StringContent(JsonSerializer.Serialize(request), Encoding.UTF8, "application/json");
        var (resp, succeeded) = await CallServicePostAsync($"{_apiBase}/hachiko/execute", body);

        var result = await DeserializeRequiredAsync<HachikoResult>(resp);
        result.OperationId = operationId;
        result.Success &= succeeded;
        result.Timestamp = DateTime.UtcNow;
        return result;
    }

    private async Task<string> CallServiceAsync(string url)
    {
        using var request = new HttpRequestMessage(HttpMethod.Get, url);
        return await SendAsync(request);
    }

    private async Task<(string Body, bool Succeeded)> CallServicePostAsync(string url, HttpContent content, string? correlationId = null)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, url) { Content = content };
        return (await SendAsync(request, correlationId), true);
    }

    private async Task<string> DeserializeStatusAsync(string json, string serviceName)
    {
        try
        {
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.ValueKind == JsonValueKind.Object &&
                doc.RootElement.TryGetProperty("status", out var statusProp) &&
                statusProp.ValueKind == JsonValueKind.String &&
                !string.IsNullOrWhiteSpace(statusProp.GetString()))
                return statusProp.GetString()!;
        }
        catch (JsonException)
        {
            throw await FailureAsync("INVALID_STATUS_RESPONSE", serviceName);
        }
        throw await FailureAsync("MISSING_STATUS_RESPONSE", serviceName);
    }

    private async Task<double> ExtractLatencyAsync(string json)
    {
        try
        {
            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("latency", out var latencyProp))
                return -1;
            if (latencyProp.ValueKind == JsonValueKind.Number &&
                latencyProp.TryGetDouble(out var latency) && double.IsFinite(latency) && latency >= 0)
                return latency;
        }
        catch (JsonException)
        {
            throw await FailureAsync("INVALID_LATENCY_RESPONSE", "module-health");
        }
        throw await FailureAsync("INVALID_LATENCY_RESPONSE", "module-health");
    }

    private async Task<T> DeserializeRequiredAsync<T>(string json) where T : class
    {
        try
        {
            using var document = JsonDocument.Parse(json);
            if (document.RootElement.ValueKind == JsonValueKind.Object &&
                !document.RootElement.EnumerateObject().Any())
                throw new JsonException("Empty integration response");
            var result = JsonSerializer.Deserialize<T>(json, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
            if (result is not null)
                return result;
        }
        catch (JsonException)
        {
            throw await FailureAsync("INVALID_INTEGRATION_RESPONSE", typeof(T).Name);
        }
        throw await FailureAsync("NULL_INTEGRATION_RESPONSE", typeof(T).Name);
    }

    private static bool IsHealthyStatus(string? status) =>
        string.Equals(status, "operational", StringComparison.OrdinalIgnoreCase) ||
        string.Equals(status, "healthy", StringComparison.OrdinalIgnoreCase) ||
        string.Equals(status, "active", StringComparison.OrdinalIgnoreCase) ||
        string.Equals(status, "ready", StringComparison.OrdinalIgnoreCase) ||
        string.Equals(status, "ok", StringComparison.OrdinalIgnoreCase);

    private async Task<string> SendAsync(HttpRequestMessage request, string? correlationId = null)
    {
        correlationId ??= Guid.NewGuid().ToString();
        request.Headers.Add("x-correlation-id", correlationId);
        try
        {
            using var response = await _httpClient.SendAsync(request);
            if (!response.IsSuccessStatusCode)
                throw await FailureAsync("INTEGRATION_HTTP_ERROR", request.Method.Method, correlationId,
                    (int)response.StatusCode);
            return await response.Content.ReadAsStringAsync();
        }
        catch (HttpRequestException)
        {
            throw await FailureAsync("INTEGRATION_TRANSPORT_ERROR", request.Method.Method, correlationId);
        }
        catch (OperationCanceledException)
        {
            throw await FailureAsync("INTEGRATION_TIMEOUT", request.Method.Method, correlationId);
        }
    }

    private async Task<InvalidOperationException> FailureAsync(string code, string operation,
        string? correlationId = null, int? httpStatus = null)
    {
        correlationId ??= Guid.NewGuid().ToString();
        var envelope = new
        {
            eventType = "integration.dependency.failed", correlationId, causationId = correlationId,
            timestampUtc = DateTime.UtcNow, severity = "HIGH", source = "InspectorGadget.IntegrationService",
            error = new { code, operation, httpStatus }
        };
        _logger.LogError("{IntegrationError}", JsonSerializer.Serialize(envelope));
        try
        {
            await _messageBus.PublishAsync("korenet-infrastructure-errors", envelope);
        }
        catch (Exception error)
        {
            _logger.LogError("{IntegrationError}", JsonSerializer.Serialize(new
            {
                eventType = "integration.error.delivery.failed", correlationId, causationId = correlationId,
                timestampUtc = DateTime.UtcNow, severity = "HIGH", source = "InspectorGadget.IntegrationService",
                errorType = error.GetType().Name
            }));
            throw new InvalidOperationException($"Integration error delivery failed ({correlationId}).");
        }
        return new InvalidOperationException($"Integration dependency failed: {code} ({correlationId}).");
    }
}
