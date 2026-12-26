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
    public interface IOrchestratorService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);
    }

    public class OrchestratorService : IOrchestratorService
    {
        private readonly ILogger<OrchestratorService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;
        private const string ClusterBaseUrl = "http://korenet-orchestrator.korenet.svc.cluster.local:8080";

        public OrchestratorService(ILogger<OrchestratorService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;
        }

        public async Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default)
        {
            _logger.LogInformation("Orchestrator executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{ClusterBaseUrl}/api/orchestrator/execute", payload, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                var detail = await response.Content.ReadAsStringAsync(ct);
                throw new HttpRequestException(
                    $"Orchestrator returned {(int)response.StatusCode} for {operation}: {detail}",
                    null,
                    response.StatusCode);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogError(ex, "Orchestrator service unavailable for operation {Operation}", operation);
                throw new InvalidOperationException(
                    $"Orchestrator operation '{operation}' could not be executed.", ex);
            }
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Orchestrator getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/orchestrator/status/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                var detail = await response.Content.ReadAsStringAsync(ct);
                throw new HttpRequestException(
                    $"Orchestrator returned {(int)response.StatusCode} for status {id}: {detail}",
                    null,
                    response.StatusCode);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogError(ex, "Orchestrator service unavailable for status {Id}", id);
                throw new InvalidOperationException($"Orchestrator status '{id}' is unavailable.", ex);
            }
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Orchestrator validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{ClusterBaseUrl}/api/orchestrator/validate/{id}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid)) return valid.GetBoolean();
                    if (result.TryGetProperty("success", out var success)) return success.GetBoolean();
                    throw new InvalidOperationException(
                        $"Orchestrator validation response for '{id}' contains no validity field.");
                }
                var detail = await response.Content.ReadAsStringAsync(ct);
                throw new HttpRequestException(
                    $"Orchestrator returned {(int)response.StatusCode} for validation {id}: {detail}",
                    null,
                    response.StatusCode);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogError(ex, "Orchestrator service unavailable for validation {Id}", id);
                throw new InvalidOperationException($"Orchestrator validation '{id}' is unavailable.", ex);
            }
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            using var client = _httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(10);
            try
            {
                var response = await client.GetAsync($"{ClusterBaseUrl}/health", ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (!response.IsSuccessStatusCode)
                    throw new HttpRequestException(
                        $"Orchestrator health returned {(int)response.StatusCode}: {body}",
                        null,
                        response.StatusCode);
                return JsonSerializer.Deserialize<JsonElement>(body);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or JsonException)
            {
                _logger.LogError(ex, "Orchestrator health is unavailable");
                throw new InvalidOperationException("Orchestrator health is unavailable.", ex);
            }
        }
    }
}
