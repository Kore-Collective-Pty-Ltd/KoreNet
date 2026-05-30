using System;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Services
{
    public interface ISwiftGpiExternalTracker
    {
        Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default);
    }

    /// <summary>
    /// Live SWIFT GPI tracker � no simulated ACSC. Fail-closed when API key missing.
    /// </summary>
    public sealed class SwiftGpiExternalTracker : ISwiftGpiExternalTracker
    {
        private readonly ILogger<SwiftGpiExternalTracker> _logger;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

        public SwiftGpiExternalTracker(
            ILogger<SwiftGpiExternalTracker> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
        }

        public async Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default)
        {
            var result = new UetrTrackerStatus
            {
                Uetr = uetr,
                Rail = rail,
                QueriedAt = DateTime.UtcNow,
                IsSimulated = false,
                TrackerAvailable = false,
                Found = false,
                PlatformRecordFound = false,
            };

            if (!string.Equals(rail, "SWIFT", StringComparison.OrdinalIgnoreCase))
            {
                result.Status = "UNSUPPORTED_RAIL";
                result.Description = $"External tracker not implemented for rail {rail}";
                result.TrackerSource = "NONE";
                return result;
            }

            var apiKey = _configuration["SwiftGpi:ApiKey"]
                ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");
            if (string.IsNullOrWhiteSpace(apiKey))
            {
                _logger.LogWarning(
                    "SWIFT GPI: ApiKey not configured � returning NOT_CONFIGURED (no simulation) for UETR {Uetr}",
                    uetr);
                result.Status = "NOT_CONFIGURED";
                result.Description =
                    "SWIFT GPI tracker API key not configured (SwiftGpi:ApiKey). Simulated ACSC responses are disabled.";
                result.TrackerSource = "NONE";
                return result;
            }

            var gpiApiUrl = (_configuration["SwiftGpi:ApiUrl"] ?? "https://gpi-tracker.swift.com/api/v1").TrimEnd('/');
            var client = _httpClientFactory.CreateClient("SwiftGpi");
            var request = new HttpRequestMessage(HttpMethod.Get, $"{gpiApiUrl}/payments/{uetr:D}");
            request.Headers.TryAddWithoutValidation("Authorization", $"Bearer {apiKey}");
            request.Headers.TryAddWithoutValidation("Accept", "application/json");

            try
            {
                var response = await client.SendAsync(request, ct).ConfigureAwait(false);
                result.TrackerAvailable = true;
                result.TrackerSource = "SWIFT_GPI_LIVE";

                if (!response.IsSuccessStatusCode)
                {
                    result.Status = "GPI_QUERY_FAILED";
                    result.Description = $"SWIFT GPI HTTP {(int)response.StatusCode}";
                    return result;
                }

                var content = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
                using var doc = JsonDocument.Parse(content);
                var root = doc.RootElement;
                var status = root.TryGetProperty("status", out var s) ? s.GetString() : null;
                var lastUpdated = root.TryGetProperty("lastUpdated", out var lu) ? lu.GetString() : null;

                result.Status = string.IsNullOrWhiteSpace(status) ? "UNKNOWN" : status!;
                result.Description = GpiStatusDescription(result.Status);
                result.Found = IsActionableGpiStatus(result.Status);
                if (DateTime.TryParse(lastUpdated, out var dt))
                    result.LastUpdated = dt;
                else
                    result.LastUpdated = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT GPI query failed for UETR {Uetr}", uetr);
                result.Status = "GPI_QUERY_ERROR";
                result.Description = ex.Message;
                result.TrackerSource = "SWIFT_GPI_LIVE";
                result.TrackerAvailable = true;
                return result;
            }
        }

        private static bool IsActionableGpiStatus(string status) =>
            !string.IsNullOrWhiteSpace(status)
            && !string.Equals(status, "NOT_CONFIGURED", StringComparison.OrdinalIgnoreCase)
            && !string.Equals(status, "UNKNOWN", StringComparison.OrdinalIgnoreCase);

        private static string GpiStatusDescription(string status) =>
            status.ToUpperInvariant() switch
            {
                "ACSP" => "Accepted Settlement In Process",
                "ACCC" => "Accepted Settlement Completed",
                "ACSC" => "Accepted Settlement Completed Debitor Account",
                "RJCT" => "Rejected",
                "PDNG" => "Pending",
                "CANC" => "Cancelled",
                _ => status,
            };
    }

    internal sealed class NoOpSwiftGpiExternalTracker : ISwiftGpiExternalTracker
    {
        public Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default)
        {
            return Task.FromResult(new UetrTrackerStatus
            {
                Uetr = uetr,
                Rail = rail,
                Status = "NOT_CONFIGURED",
                Description = "GPI tracker service not registered",
                TrackerSource = "NONE",
                IsSimulated = false,
                TrackerAvailable = false,
                Found = false,
                PlatformRecordFound = false,
                QueriedAt = DateTime.UtcNow,
            });
        }
    }
}
