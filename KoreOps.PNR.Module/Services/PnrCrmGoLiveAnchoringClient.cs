using System.Net.Http.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Anchors PNR control-plane state to CRM (GoLiveStatus field). Best-effort \x97 arming does not fail if CRM is unreachable.
/// </summary>
public interface IPnrCrmGoLiveAnchoringClient
{
    bool IsConfigured { get; }
    Task<bool> SetGoLiveStatusAsync(string status, Guid correlationId, object? metadata = null, CancellationToken ct = default);
}

public sealed class PnrCrmGoLiveAnchoringClient : IPnrCrmGoLiveAnchoringClient
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<PnrCrmGoLiveAnchoringClient> _logger;
    private readonly string? _endpoint;
    private readonly string? _apiKey;

    public PnrCrmGoLiveAnchoringClient(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<PnrCrmGoLiveAnchoringClient> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
        _endpoint = configuration["Escalation:Crm:CrmApiEndpoint"]
            ?? configuration["CRM:ApiEndpoint"]
            ?? configuration["PnrControlPlane:CrmApiEndpoint"];
        _apiKey = configuration["Escalation:Crm:CrmApiKey"]
            ?? configuration["CRM:ApiKey"]
            ?? Environment.GetEnvironmentVariable("CRM_API_KEY")
            ?? Environment.GetEnvironmentVariable("SENTINEL_BEARER");
    }

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_endpoint);

    public async Task<bool> SetGoLiveStatusAsync(
        string status,
        Guid correlationId,
        object? metadata = null,
        CancellationToken ct = default)
    {
        if (!IsConfigured)
        {
            _logger.LogWarning("CRM not configured [byte 0x97] GoLiveStatus={Status} not anchored", status);
            return false;
        }

        var payload = new
        {
            goLiveStatus = status,
            correlationId,
            source = "KoreOps.PNR.ControlPlane",
            updatedAtUtc = DateTime.UtcNow,
            metadata
        };

        using var request = new HttpRequestMessage(HttpMethod.Put, $"{_endpoint!.TrimEnd('/')}/pnr/go-live-status")
        {
            Content = JsonContent.Create(payload)
        };
        if (!string.IsNullOrWhiteSpace(_apiKey))
            request.Headers.Add("X-API-Key", _apiKey);

        try
        {
            using var response = await _httpClient.SendAsync(request, ct);
            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("CRM GoLiveStatus anchored: {Status} correlationId={CorrelationId}", status, correlationId);
                return true;
            }

            var body = await response.Content.ReadAsStringAsync(ct);
            _logger.LogWarning(
                "CRM GoLiveStatus anchor failed: {Status} http={(StatusCode)} body={Body}",
                status, (int)response.StatusCode, body);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "CRM GoLiveStatus anchor error for {Status}", status);
            return false;
        }
    }
}
