using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

/// <summary>
/// Production fail-closed implementations for AI/ML and auxiliary integration services.
/// Each service uses IHttpClientFactory for proper socket pooling and throws on failure.
/// </summary>

public class SniffSniffService : ISniffSniffService
{
    private readonly ILogger<SniffSniffService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public SniffSniffService(ILogger<SniffSniffService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> AnalyzePatternAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:SniffSniff:Url"]
            ?? Environment.GetEnvironmentVariable("SNIFFSNIFF_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/sniffsniff";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/analyze-pattern", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("SniffSniff pattern analysis failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"SniffSniff pattern analysis failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "ANALYZED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "SniffSniff API unreachable — fail-closed");
            throw new InvalidOperationException($"SniffSniff API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "SniffSniff API timed out — fail-closed");
            throw new InvalidOperationException($"SniffSniff API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class HummingbirdService : IHummingbirdService
{
    private readonly ILogger<HummingbirdService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public HummingbirdService(ILogger<HummingbirdService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> AnalyzeBehaviorAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:Hummingbird:Url"]
            ?? Environment.GetEnvironmentVariable("HUMMINGBIRD_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/hummingbird";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/analyze-behavior", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Hummingbird behavior analysis failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Hummingbird behavior analysis failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "ANALYZED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Hummingbird API unreachable — fail-closed");
            throw new InvalidOperationException($"Hummingbird API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "Hummingbird API timed out — fail-closed");
            throw new InvalidOperationException($"Hummingbird API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class KoreAIService : IKoreAIService
{
    private readonly ILogger<KoreAIService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public KoreAIService(ILogger<KoreAIService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> AnalyzeRiskAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:KoreAI:Url"]
            ?? Environment.GetEnvironmentVariable("KOREAI_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/kore-ai";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/analyze-risk", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("KoreAI risk analysis failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"KoreAI risk analysis failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "ANALYZED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "KoreAI API unreachable — fail-closed");
            throw new InvalidOperationException($"KoreAI API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "KoreAI API timed out — fail-closed");
            throw new InvalidOperationException($"KoreAI API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class DevinAIService : IDevinAIService
{
    private readonly ILogger<DevinAIService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public DevinAIService(ILogger<DevinAIService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> AnalyzeComplianceAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:DevinAI:Url"]
            ?? Environment.GetEnvironmentVariable("DEVINAI_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/devin-ai";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/analyze-compliance", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("DevinAI compliance analysis failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"DevinAI compliance analysis failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "ANALYZED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "DevinAI API unreachable — fail-closed");
            throw new InvalidOperationException($"DevinAI API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "DevinAI API timed out — fail-closed");
            throw new InvalidOperationException($"DevinAI API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class NvidiaAIFoundryService : INvidiaAIFoundryService
{
    private readonly ILogger<NvidiaAIFoundryService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public NvidiaAIFoundryService(ILogger<NvidiaAIFoundryService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> AnalyzeAdvancedAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:NvidiaAIFoundry:Url"]
            ?? Environment.GetEnvironmentVariable("NVIDIA_AI_FOUNDRY_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/nvidia-ai-foundry";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/analyze-advanced", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("NVIDIA AI Foundry analysis failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"NVIDIA AI Foundry analysis failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "ANALYZED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "NVIDIA AI Foundry API unreachable — fail-closed");
            throw new InvalidOperationException($"NVIDIA AI Foundry API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "NVIDIA AI Foundry API timed out — fail-closed");
            throw new InvalidOperationException($"NVIDIA AI Foundry API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class SentinelPersonaService : ISentinelPersonaService
{
    private readonly ILogger<SentinelPersonaService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public SentinelPersonaService(ILogger<SentinelPersonaService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> ValidatePersonaAccessAsync(object request, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:Sentinel:Url"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/sentinel";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");
        var json = System.Text.Json.JsonSerializer.Serialize(request);
        var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");

        try
        {
            var response = await httpClient.PostAsync($"{endpoint}/persona/validate", content, ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Sentinel persona validation failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Sentinel persona validation failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["status"] = "VALIDATED" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Sentinel API unreachable — fail-closed");
            throw new InvalidOperationException($"Sentinel API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "Sentinel API timed out — fail-closed");
            throw new InvalidOperationException($"Sentinel API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}

public class ComprehensiveSettlementOrchestratorService : IComprehensiveSettlementOrchestrator
{
    private readonly ILogger<ComprehensiveSettlementOrchestratorService> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;

    public ComprehensiveSettlementOrchestratorService(ILogger<ComprehensiveSettlementOrchestratorService> logger, IConfiguration configuration, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _configuration = configuration;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<object> GetStageStatusAsync(string stageId, CancellationToken ct = default)
    {
        var endpoint = _configuration["Integrations:Settlement:Url"]
            ?? Environment.GetEnvironmentVariable("SETTLEMENT_API_ENDPOINT")
            ?? "https://api.korenet.cloud/api/v1/settlement";

        var httpClient = _httpClientFactory.CreateClient("KoreIntegration");

        try
        {
            var response = await httpClient.GetAsync($"{endpoint}/stages/{Uri.EscapeDataString(stageId)}/status", ct);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Settlement stage status check failed: HTTP {StatusCode}", response.StatusCode);
                throw new InvalidOperationException($"Settlement stage status failed: HTTP {(int)response.StatusCode}");
            }
            var body = await response.Content.ReadAsStringAsync(ct);
            return System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(body)
                ?? new Dictionary<string, object> { ["stageId"] = stageId, ["status"] = "UNKNOWN" };
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Settlement API unreachable — fail-closed");
            throw new InvalidOperationException($"Settlement API unreachable (fail-closed): {ex.Message}", ex);
        }
        catch (TaskCanceledException ex)
        {
            _logger.LogError(ex, "Settlement API timed out — fail-closed");
            throw new InvalidOperationException($"Settlement API timed out (fail-closed): {ex.Message}", ex);
        }
    }
}
