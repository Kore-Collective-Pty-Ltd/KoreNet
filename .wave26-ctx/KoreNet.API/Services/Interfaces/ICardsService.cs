using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ICardsService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);
    }

    /// <summary>
    /// Dispatches card operations to the korenet-cards cluster. Fail-closed when unreachable.
    /// </summary>
    public sealed class CardsService : ICardsService
    {
        private readonly ILogger<CardsService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _baseUrl;

        public CardsService(
            ILogger<CardsService> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _baseUrl = (configuration["Cards:ClusterBaseUrl"]
                ?? Environment.GetEnvironmentVariable("CARDS_CLUSTER_URL")
                ?? "http://korenet-cards.korenet.svc.cluster.local:8080").TrimEnd('/');
        }

        public async Task<object> ExecuteAsync(
            string operation,
            Dictionary<string, object> parameters,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Cards executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient(nameof(CardsService));
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{_baseUrl}/api/cards/execute", payload, ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && !string.IsNullOrWhiteSpace(body))
                {
                    return JsonSerializer.Deserialize<JsonElement>(body);
                }

                _logger.LogWarning(
                    "Cards service returned {Status} for operation {Operation}: {Body}",
                    (int)response.StatusCode, operation, body);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogWarning(ex, "Cards service unreachable for operation {Operation}", operation);
            }

            return new
            {
                success = false,
                error = "CARDS_SERVICE_UNAVAILABLE",
                operation,
                timestamp = DateTime.UtcNow
            };
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Cards getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient(nameof(CardsService));
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{_baseUrl}/api/cards/status/{Uri.EscapeDataString(id)}", ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && !string.IsNullOrWhiteSpace(body))
                {
                    return JsonSerializer.Deserialize<JsonElement>(body);
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogWarning(ex, "Cards service unreachable for status {Id}", id);
            }

            return new
            {
                success = false,
                error = "CARDS_SERVICE_UNAVAILABLE",
                id,
                timestamp = DateTime.UtcNow
            };
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("Cards validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient(nameof(CardsService));
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{_baseUrl}/api/cards/validate/{Uri.EscapeDataString(id)}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid))
                    {
                        return valid.GetBoolean();
                    }

                    if (result.TryGetProperty("success", out var success))
                    {
                        return success.GetBoolean();
                    }
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogWarning(ex, "Cards service unreachable for validate {Id}", id);
            }

            return false;
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            try
            {
                using var client = _httpClientFactory.CreateClient(nameof(CardsService));
                client.Timeout = TimeSpan.FromSeconds(10);
                var response = await client.GetAsync($"{_baseUrl}/health", ct);
                var body = await response.Content.ReadAsStringAsync(ct);
                if (response.IsSuccessStatusCode && !string.IsNullOrWhiteSpace(body))
                {
                    return JsonSerializer.Deserialize<JsonElement>(body);
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException)
            {
                _logger.LogWarning(ex, "Cards cluster health probe failed");
            }

            return new
            {
                service = "Cards",
                success = false,
                status = "UNAVAILABLE",
                error = "CARDS_SERVICE_UNAVAILABLE",
                timestamp = DateTime.UtcNow
            };
        }
    }
}
