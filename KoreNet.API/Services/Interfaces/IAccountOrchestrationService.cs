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
    public interface IAccountOrchestrationService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);
    }

    public class AccountOrchestrationService : IAccountOrchestrationService
    {
        private readonly ILogger<AccountOrchestrationService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private const string ClusterBaseUrl = "http://korenet-accounts.korenet.svc.cluster.local:8080";

        public AccountOrchestrationService(ILogger<AccountOrchestrationService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
        }

        public async Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default)
        {
            _logger.LogInformation("AccountOrchestration executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{ClusterBaseUrl}/api/accounts/execute", payload, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                _logger.LogWarning("AccountOrchestration service returned {Status} for operation {Operation}", (int)response.StatusCode, operation);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "AccountOrchestration service unreachable for operation {Operation}", operation);
            }
            return new { success = false, operation, status = "UNKNOWN", reason = "service_unavailable", timestamp = DateTime.UtcNow };
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("AccountOrchestration getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/accounts/status/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "AccountOrchestration service unreachable for status {Id}", id);
            }
            return new { id, status = "UNKNOWN", reason = "service_unavailable", timestamp = DateTime.UtcNow };
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("AccountOrchestration validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/accounts/validate/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid)) return valid.GetBoolean();
                    if (result.TryGetProperty("success", out var success)) return success.GetBoolean();
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "AccountOrchestration service unreachable for validate {Id}", id);
            }
            return false;
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            return new { service = "AccountOrchestration", status = "UNKNOWN", reason = "health_not_probed", version = "7.7.7", timestamp = DateTime.UtcNow };
        }
    }
}
