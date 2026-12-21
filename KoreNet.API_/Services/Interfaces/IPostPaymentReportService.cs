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
    public interface IPostPaymentReportService
    {
        Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default);
        Task<object> GetStatusAsync(string id, CancellationToken ct = default);
        Task<bool> ValidateAsync(string id, CancellationToken ct = default);
        Task<object> GetHealthAsync(CancellationToken ct = default);
    }

    public class PostPaymentReportService : IPostPaymentReportService
    {
        private readonly ILogger<PostPaymentReportService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _baseUrl;

        public PostPaymentReportService(ILogger<PostPaymentReportService> logger, IHttpClientFactory httpClientFactory, IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _baseUrl = (configuration["PostPaymentReport:BaseUrl"] ??
                "http://korenet-reports.korenet.svc.cluster.local:8080").TrimEnd('/');
        }

        public async Task<object> ExecuteAsync(string operation, Dictionary<string, object> parameters, CancellationToken ct = default)
        {
            _logger.LogInformation("PostPaymentReport executing operation {Operation}", operation);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var payload = new { operation, parameters, requestedAt = DateTime.UtcNow };
                var response = await client.PostAsJsonAsync($"{_baseUrl}/api/reports/execute", payload, ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
                _logger.LogWarning("PostPaymentReport service returned {Status} for operation {Operation}", (int)response.StatusCode, operation);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "PostPaymentReport service unreachable for operation {Operation}", operation);
            }
            return new
            {
                success = false,
                operation,
                status = "UNKNOWN",
                reason = "report_service_unavailable",
                timestamp = DateTime.UtcNow
            };
        }

        public async Task<object> GetStatusAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("PostPaymentReport getting status for {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{_baseUrl}/api/reports/status/{Uri.EscapeDataString(id)}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    return result;
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "PostPaymentReport service unreachable for status {Id}", id);
            }
            return new { id, status = "UNKNOWN", reason = "report_service_unavailable", timestamp = DateTime.UtcNow };
        }

        public async Task<bool> ValidateAsync(string id, CancellationToken ct = default)
        {
            _logger.LogInformation("PostPaymentReport validating {Id}", id);
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{_baseUrl}/api/reports/validate/{Uri.EscapeDataString(id)}", ct);
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                    if (result.TryGetProperty("valid", out var valid)) return valid.GetBoolean();
                    if (result.TryGetProperty("success", out var success)) return success.GetBoolean();
                }
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "PostPaymentReport service unreachable for validate {Id}", id);
            }
            return false;
        }

        public async Task<object> GetHealthAsync(CancellationToken ct = default)
        {
            try
            {
                using var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(15);
                var response = await client.GetAsync($"{_baseUrl}/health", ct);
                if (response.IsSuccessStatusCode)
                {
                    return await response.Content.ReadFromJsonAsync<JsonElement>(cancellationToken: ct);
                }

                _logger.LogWarning("PostPaymentReport health endpoint returned {Status}", (int)response.StatusCode);
            }
            catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or OperationCanceledException)
            {
                _logger.LogWarning(ex, "PostPaymentReport health endpoint is unreachable");
            }

            return new
            {
                service = "PostPaymentReport",
                status = "UNKNOWN",
                reason = "report_service_unavailable",
                timestamp = DateTime.UtcNow
            };
        }
    }
}
