using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services
{
    public interface ISentinelService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);
    }

    public class SentinelService : ISentinelService
    {
        private readonly ILogger<SentinelService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        public SentinelService(ILogger<SentinelService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
        }

        private string ResolveClusterBaseUrl() =>
            _configuration["Sentinel:ClusterBaseUrl"]
            ?? Environment.GetEnvironmentVariable("SENTINEL_CLUSTER_BASE_URL")
            ?? "http://korenet-sentinel.korenet.svc.cluster.local:8080";

        public async Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default)
        {
            _logger.LogInformation("Sentinel executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{ResolveClusterBaseUrl()}/api/sentinel/execute", payload, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                _logger.LogWarning("Sentinel service returned {Status} for operation {Operation}", (int)response.StatusCode, operation);
                return new
                {
                    success = false,
                    operation,
                    error = "SENTINEL_CLUSTER_HTTP_ERROR",
                    statusCode = (int)response.StatusCode,
                    timestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "Sentinel service unreachable for operation {Operation}", operation);
            }
            return new
            {
                success = false,
                operation,
                error = "SENTINEL_CLUSTER_UNAVAILABLE",
                timestamp = DateTime.UtcNow
            };
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Sentinel getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ResolveClusterBaseUrl()}/api/sentinel/status/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "Sentinel service unreachable for status {Id}", id);
            }
            return new { id, success = false, status = "UNAVAILABLE", error = "SENTINEL_CLUSTER_UNAVAILABLE", timestamp = DateTime.UtcNow };
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Sentinel validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ResolveClusterBaseUrl()}/api/sentinel/validate/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid)) return valid.GetBoolean();
                    if (result.TryGetProperty("success", out var success)) return success.GetBoolean();
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "Sentinel service unreachable for validate {Id}", id);
            }
            return false;
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(10);
                var response = await client.GetAsync($"{ResolveClusterBaseUrl()}/health", ct);
                if (response.IsSuccessStatusCode)
                {
                    var payload = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (payload.ValueKind != JsonValueKind.Undefined && payload.ValueKind != JsonValueKind.Null)
                    {
                        return payload;
                    }
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "Sentinel health probe failed");
            }

            return new { service = "Sentinel", status = "UNAVAILABLE", success = false, timestamp = DateTime.UtcNow };
        }
    }
}
