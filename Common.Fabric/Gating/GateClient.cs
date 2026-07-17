using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Gating;

/// <summary>
/// Client for Sentinel Gate API authorization and acknowledgment.
/// </summary>
public interface IGateClient
{
    Task<GateAuthorizeResponse> AuthorizeAsync(string actionType, object payload, GateContext? context = null, string? tierHint = null);
    Task<GateAckResponse> AcknowledgeAsync(string actionId, string decisionToken, string humanApprover, string ackMethod = "MANUAL_UI", string? signature = null);
    Task<GateStatusResponse?> GetStatusAsync(string actionId);
    Dictionary<string, string> GetGateHeaders(GateAuthorizeResponse decision, GateAckResponse? ack = null, object? payload = null);
}

public class GateClient : IGateClient
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<GateClient> _logger;
    private readonly string _gateUrl;
    private readonly int _timeout;
    private readonly string _callerService;

    public GateClient(
        HttpClient httpClient,
        ILogger<GateClient> logger,
        string? gateUrl = null,
        int timeout = 10,
        string callerService = "dotnet-genesis-reconcile")
    {
        _httpClient = httpClient;
        _logger = logger;
        _gateUrl = gateUrl ?? Environment.GetEnvironmentVariable("SENTINEL_GATE_URL") ?? "https://sentinel.korenet.cloud";
        _timeout = int.TryParse(Environment.GetEnvironmentVariable("SENTINEL_GATE_TIMEOUT"), out var t) ? t : timeout;
        _callerService = callerService;
        
        _httpClient.Timeout = TimeSpan.FromSeconds(_timeout);
        _logger.LogInformation("GateClient initialized with URL: {GateUrl}", _gateUrl);
    }

    public async Task<GateAuthorizeResponse> AuthorizeAsync(
        string actionType,
        object payload,
        GateContext? context = null,
        string? tierHint = null)
    {
        var intentHash = ComputeIntentHash(payload);
        
        var request = new GateAuthorizeRequest
        {
            ActionType = actionType,
            IntentHash = intentHash,
            TierHint = tierHint ?? "AUTO",
            Context = context ?? new GateContext { Service = _callerService }
        };

        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_gateUrl}/api/gate/authorize", request);
            
            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Gate authorization failed: {StatusCode} - {Error}", response.StatusCode, error);
                throw new GateAuthorizationException($"Gate authorization failed with status {response.StatusCode}: {error}");
            }

            var result = await response.Content.ReadFromJsonAsync<GateAuthorizeResponse>();
            if (result == null)
            {
                throw new GateAuthorizationException("Gate authorization returned null response");
            }

            _logger.LogInformation(
                "Gate authorization for {ActionType}: {Decision} (Tier {Tier}, ActionId: {ActionId})",
                actionType, result.Decision, result.Tier, result.ActionId);

            return result;
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Gate authorization request failed");
            throw new GateAuthorizationException($"Gate authorization request failed: {ex.Message}", ex);
        }
    }

    public async Task<GateAckResponse> AcknowledgeAsync(
        string actionId,
        string decisionToken,
        string humanApprover,
        string ackMethod = "MANUAL_UI",
        string? signature = null)
    {
        var request = new GateAckRequest
        {
            ActionId = actionId,
            DecisionToken = decisionToken,
            HumanApprover = humanApprover,
            HumanAckMethod = ackMethod,
            HumanAckSignature = signature
        };

        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{_gateUrl}/api/gate/ack", request);
            
            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Gate ACK failed: {StatusCode} - {Error}", response.StatusCode, error);
                throw new GateAckException($"Gate ACK failed with status {response.StatusCode}: {error}");
            }

            var result = await response.Content.ReadFromJsonAsync<GateAckResponse>();
            if (result == null)
            {
                throw new GateAckException("Gate ACK returned null response");
            }

            _logger.LogInformation(
                "Gate ACK for {ActionId}: {Decision} (AuditRef: {AuditRef})",
                actionId, result.Decision, result.AuditRef);

            return result;
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Gate ACK request failed");
            throw new GateAckException($"Gate ACK request failed: {ex.Message}", ex);
        }
    }

    public async Task<GateStatusResponse?> GetStatusAsync(string actionId)
    {
        try
        {
            var response = await _httpClient.GetAsync($"{_gateUrl}/api/gate/status/{actionId}");
            
            if (response.StatusCode == System.Net.HttpStatusCode.NotFound)
            {
                return null;
            }

            if (!response.IsSuccessStatusCode)
            {
                _logger.LogError("Gate status check failed: {StatusCode}", response.StatusCode);
                return null;
            }

            return await response.Content.ReadFromJsonAsync<GateStatusResponse>();
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Gate status request failed");
            return null;
        }
    }

    public Dictionary<string, string> GetGateHeaders(
        GateAuthorizeResponse decision,
        GateAckResponse? ack = null,
        object? payload = null)
    {
        var headers = new Dictionary<string, string>
        {
            [GateHeaders.DecisionToken] = decision.DecisionToken,
            [GateHeaders.CallerService] = _callerService
        };

        if (ack != null)
        {
            headers[GateHeaders.AckToken] = ack.AckToken;
        }

        if (payload != null)
        {
            headers[GateHeaders.IntentHash] = ComputeIntentHash(payload);
        }

        return headers;
    }

    private static string ComputeIntentHash(object payload)
    {
        var json = JsonSerializer.Serialize(payload, new JsonSerializerOptions
        {
            PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
            DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
            WriteIndented = false
        });
        
        // Sort keys for determinism
        var doc = JsonDocument.Parse(json);
        var sortedJson = SortJsonKeys(doc.RootElement);
        
        var hashBytes = SHA256.HashData(Encoding.UTF8.GetBytes(sortedJson));
        return Convert.ToHexString(hashBytes).ToLowerInvariant();
    }

    private static string SortJsonKeys(JsonElement element)
    {
        return element.ValueKind switch
        {
            JsonValueKind.Object => SortObject(element),
            JsonValueKind.Array => SortArray(element),
            _ => element.GetRawText()
        };
    }

    private static string SortObject(JsonElement element)
    {
        var properties = element.EnumerateObject()
            .OrderBy(p => p.Name, StringComparer.Ordinal)
            .Select(p => $"\"{p.Name}\":{SortJsonKeys(p.Value)}");
        return "{" + string.Join(",", properties) + "}";
    }

    private static string SortArray(JsonElement element)
    {
        var items = element.EnumerateArray().Select(SortJsonKeys);
        return "[" + string.Join(",", items) + "]";
    }
}

#region Request/Response Models

public class GateAuthorizeRequest
{
    [JsonPropertyName("actionType")]
    public string ActionType { get; set; } = string.Empty;

    [JsonPropertyName("tierHint")]
    public string? TierHint { get; set; }

    [JsonPropertyName("intentHash")]
    public string IntentHash { get; set; } = string.Empty;

    [JsonPropertyName("context")]
    public GateContext? Context { get; set; }
}

public class GateContext
{
    [JsonPropertyName("runId")]
    public string? RunId { get; set; }

    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    [JsonPropertyName("amount")]
    public decimal? Amount { get; set; }

    [JsonPropertyName("currency")]
    public string? Currency { get; set; }

    [JsonPropertyName("service")]
    public string? Service { get; set; }
}

public class GateAuthorizeResponse
{
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("tier")]
    public string Tier { get; set; } = string.Empty;

    [JsonPropertyName("decisionToken")]
    public string DecisionToken { get; set; } = string.Empty;

    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;

    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;

    public bool IsAllowed => Decision == "ALLOW";
    public bool RequiresAck => Decision == "REQUIRE_ACK";
    public bool IsDenied => Decision == "DENY";
}

public class GateAckRequest
{
    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;

    [JsonPropertyName("decisionToken")]
    public string DecisionToken { get; set; } = string.Empty;

    [JsonPropertyName("humanApprover")]
    public string HumanApprover { get; set; } = string.Empty;

    [JsonPropertyName("humanAckMethod")]
    public string HumanAckMethod { get; set; } = "MANUAL_UI";

    [JsonPropertyName("humanAckSignature")]
    public string? HumanAckSignature { get; set; }
}

public class GateAckResponse
{
    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("ackToken")]
    public string AckToken { get; set; } = string.Empty;

    [JsonPropertyName("expiresAt")]
    public DateTime ExpiresAt { get; set; }

    [JsonPropertyName("auditRef")]
    public string AuditRef { get; set; } = string.Empty;

    public bool IsAllowed => Decision == "ALLOW";
}

public class GateStatusResponse
{
    [JsonPropertyName("actionId")]
    public string ActionId { get; set; } = string.Empty;

    [JsonPropertyName("actionType")]
    public string ActionType { get; set; } = string.Empty;

    [JsonPropertyName("tier")]
    public string Tier { get; set; } = string.Empty;

    [JsonPropertyName("decision")]
    public string Decision { get; set; } = string.Empty;

    [JsonPropertyName("isAcknowledged")]
    public bool IsAcknowledged { get; set; }

    [JsonPropertyName("ackApprover")]
    public string? AckApprover { get; set; }
}

#endregion

#region Exceptions

public class GateAuthorizationException : Exception
{
    public GateAuthorizationException(string message) : base(message) { }
    public GateAuthorizationException(string message, Exception inner) : base(message, inner) { }
}

public class GateAckException : Exception
{
    public GateAckException(string message) : base(message) { }
    public GateAckException(string message, Exception inner) : base(message, inner) { }
}

#endregion
