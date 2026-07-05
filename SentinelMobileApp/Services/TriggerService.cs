using System.Text.Json;
using Microsoft.Extensions.Configuration;
using SentinelMobileApp.Models;

namespace SentinelMobileApp.Services;

public interface ITriggerService
{
    Task<string> SendTriggerAsync(KrptTrigger trigger);
}

public class TriggerService : ITriggerService
{
    private readonly HttpClient _httpClient;
    private readonly string _apiBaseUrl;

    public TriggerService(HttpClient httpClient, IConfiguration configuration)
    {
        _httpClient = httpClient;
        _apiBaseUrl = configuration["SentinelApi:BaseUrl"] ?? Environment.GetEnvironmentVariable("SENTINEL_API_BASE_URL") ?? "https://sentinelapi.korenet.cloud";
    }

    public async Task<string> SendTriggerAsync(KrptTrigger trigger)
    {
        try
        {
            var json = JsonSerializer.Serialize(trigger);
            var content = new StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var response = await _httpClient.PostAsync($"{_apiBaseUrl}/api/krpt/trigger", content);
            
            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return result;
            }
            else
            {
                var error = await response.Content.ReadAsStringAsync();
                throw new InvalidOperationException($"API Error ({response.StatusCode}): {error}");
            }
        }
        catch (HttpRequestException ex)
        {
            throw new InvalidOperationException($"Network error: {ex.Message}");
        }
        catch (Exception ex)
        {
            throw new InvalidOperationException($"Trigger processing failed: {ex.Message}");
        }
    }
}
