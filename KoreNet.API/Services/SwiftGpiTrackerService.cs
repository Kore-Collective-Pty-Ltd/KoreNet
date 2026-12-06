using KoreNet.API.Models.ISO20022;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Caching.Distributed;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface ISwiftGpiTrackerService
    {
        Task<GpiTrackingInfo?> TrackPaymentAsync(string uetr);
        Task<bool> RegisterCallbackAsync(string uetr, string callbackUrl);
        Task<GpiTrackingInfo?> PollPaymentStatusAsync(string uetr, int maxAttempts = 10, int intervalSeconds = 8);
    }

    public class SwiftGpiTrackerService : ISwiftGpiTrackerService
    {
        private readonly ILogger<SwiftGpiTrackerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions GpiCacheTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(10) };
        private static readonly JsonSerializerOptions _jsonOpts = new() { PropertyNameCaseInsensitive = true };

        public SwiftGpiTrackerService(
            ILogger<SwiftGpiTrackerService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("SwiftGpi");
            _cache = cache;
        }

        public async Task<GpiTrackingInfo?> TrackPaymentAsync(string uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                _logger.LogWarning("UETR is required for tracking");
                return null;
            }

            try
            {
                var cachedJson = await _cache.GetStringAsync($"gpi:track:{uetr}");
                if (cachedJson != null)
                {
                    var cachedInfo = JsonSerializer.Deserialize<GpiTrackingInfo>(cachedJson, _jsonOpts);
                    if (cachedInfo != null)
                    {
                        _logger.LogInformation("Retrieved cached tracking info for UETR: {UETR}", uetr);
                        return cachedInfo;
                    }
                }

                var gpiApiUrl = _configuration["SwiftGpi:ApiUrl"] ?? "https://gpi-tracker.swift.com/api/v1";
                var apiKey = _configuration["SwiftGpi:ApiKey"]
                    ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");

                if (string.IsNullOrWhiteSpace(apiKey))
                {
                    
                    _logger.LogError("SWIFT gpi API key not configured - production tracking requires valid API credentials");
                    throw new InvalidOperationException(
                        "PRODUCTION ERROR: SWIFT gpi API key is required for payment tracking. " +
                        "Configure SwiftGpi:ApiKey in appsettings.json or environment variables. " +
                        "Simulation mode is NOT allowed in production.");
                }

                var requestUrl = $"{gpiApiUrl}/payments/{uetr}";
                var request = new HttpRequestMessage(HttpMethod.Get, requestUrl);
                request.Headers.Add("Authorization", $"Bearer {apiKey}");
                request.Headers.Add("Accept", "application/json");

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var trackingInfo = JsonSerializer.Deserialize<GpiTrackingInfo>(content, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });

                    if (trackingInfo != null)
                    {
                        await _cache.SetStringAsync($"gpi:track:{uetr}", JsonSerializer.Serialize(trackingInfo), GpiCacheTtl);

                        await _auditTrail.LogAsync("SwiftGpiTrackingRetrieved", new
                        {
                            uetr,
                            status = trackingInfo.Status,
                            lastUpdated = trackingInfo.LastUpdated
                        });

                        return trackingInfo;
                    }
                }
                else
                {
                    
                    _logger.LogError("Failed to retrieve gpi tracking info for UETR: {UETR}, Status: {StatusCode}", 
                        uetr, response.StatusCode);
                    
                    var errorContent = await response.Content.ReadAsStringAsync();
                    await _auditTrail.LogAsync("SwiftGpiTrackingFailed", new
                    {
                        uetr,
                        statusCode = response.StatusCode,
                        error = errorContent
                    });
                    
                    return null;
                }

                return null;
            }
            catch (Exception ex)
            {
                
                _logger.LogError(ex, "Error tracking payment with UETR: {UETR}", uetr);
                
                await _auditTrail.LogAsync("SwiftGpiTrackingException", new
                {
                    uetr,
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                });
                
                throw;
            }
        }

        public async Task<bool> RegisterCallbackAsync(string uetr, string callbackUrl)
        {
            if (string.IsNullOrWhiteSpace(uetr) || string.IsNullOrWhiteSpace(callbackUrl))
            {
                _logger.LogWarning("UETR and callback URL are required");
                return false;
            }

            try
            {
                var gpiApiUrl = _configuration["SwiftGpi:ApiUrl"] ?? "https://gpi-tracker.swift.com/api/v1";
                var apiKey = _configuration["SwiftGpi:ApiKey"]
                    ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");

                if (string.IsNullOrWhiteSpace(apiKey))
                {
                    _logger.LogWarning("SWIFT gpi API key not configured, callback registration skipped");
                    return false;
                }

                var requestUrl = $"{gpiApiUrl}/payments/{uetr}/callbacks";
                var request = new HttpRequestMessage(HttpMethod.Post, requestUrl);
                request.Headers.Add("Authorization", $"Bearer {apiKey}");
                request.Content = JsonContent.Create(new
                {
                    callbackUrl,
                    events = new[] { "ACSP", "ACCC", "RJCT", "PDNG" }
                });

                var response = await _httpClient.SendAsync(request);

                if (response.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("SwiftGpiCallbackRegistered", new
                    {
                        uetr,
                        callbackUrl
                    });

                    _logger.LogInformation("Registered callback for UETR: {UETR} at {CallbackUrl}", uetr, callbackUrl);
                    return true;
                }
                else
                {
                    _logger.LogWarning("Failed to register callback for UETR: {UETR}, Status: {StatusCode}", 
                        uetr, response.StatusCode);
                    return false;
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering callback for UETR: {UETR}", uetr);
                return false;
            }
        }

        public async Task<GpiTrackingInfo?> PollPaymentStatusAsync(string uetr, int maxAttempts = 10, int intervalSeconds = 8)
        {
            if (string.IsNullOrWhiteSpace(uetr))
            {
                _logger.LogWarning("UETR is required for polling");
                return null;
            }

            _logger.LogInformation("Starting polling for UETR: {UETR}, MaxAttempts: {MaxAttempts}, Interval: {Interval}s", 
                uetr, maxAttempts, intervalSeconds);

            Exception? lastError = null;

            for (int attempt = 1; attempt <= maxAttempts; attempt++)
            {
                try
                {
                    var trackingInfo = await TrackPaymentAsync(uetr);

                    if (trackingInfo != null)
                    {
                        if (IsFinalStatus(trackingInfo.Status))
                        {
                            _logger.LogInformation("Payment reached final status: {Status} for UETR: {UETR} on attempt {Attempt}", 
                                trackingInfo.Status, uetr, attempt);

                            await _auditTrail.LogAsync("SwiftGpiPollingCompleted", new
                            {
                                uetr,
                                status = trackingInfo.Status,
                                attempts = attempt,
                                totalTime = attempt * intervalSeconds
                            });

                            return trackingInfo;
                        }

                        _logger.LogInformation("Payment status: {Status} for UETR: {UETR}, attempt {Attempt}/{MaxAttempts}", 
                            trackingInfo.Status, uetr, attempt, maxAttempts);
                    }

                    if (attempt < maxAttempts)
                    {
                        await Task.Delay(TimeSpan.FromSeconds(intervalSeconds));
                    }
                }
                catch (InvalidOperationException)
                {
                    // FAIL-CLOSED: a hard configuration error (e.g. missing GPI API key) will not
                    // resolve by retrying. Surface it immediately rather than polling to a silent timeout.
                    throw;
                }
                catch (Exception ex)
                {
                    lastError = ex;
                    _logger.LogError(ex, "Error polling payment status for UETR: {UETR}, attempt {Attempt}", uetr, attempt);
                }
            }

            _logger.LogWarning("Polling timeout reached for UETR: {UETR} after {MaxAttempts} attempts", uetr, maxAttempts);

            await _auditTrail.LogAsync("SwiftGpiPollingTimeout", new
            {
                uetr,
                maxAttempts,
                totalTime = maxAttempts * intervalSeconds
            });

            // FAIL-CLOSED: if polling hit hard errors, surface the last one instead of silently
            // swallowing it and returning a possibly-null final probe.
            if (lastError != null)
            {
                throw new InvalidOperationException(
                    $"SWIFT GPI polling for UETR {uetr} failed after {maxAttempts} attempts: {lastError.Message}",
                    lastError);
            }

            return await TrackPaymentAsync(uetr);
        }

        private bool IsFinalStatus(string status)
        {
            var finalStatuses = new[] { "ACCC", "RJCT", "CANC" };
            return finalStatuses.Contains(status.ToUpperInvariant());
        }

    }

    public static class GpiStatusExtensions
    {
        public static string GetStatusDescription(this string status)
        {
            return status.ToUpperInvariant() switch
            {
                "ACSP" => "Accepted Settlement In Process",
                "ACCC" => "Accepted Settlement Completed",
                "RJCT" => "Rejected",
                "PDNG" => "Pending",
                "CANC" => "Cancelled",
                "ACWC" => "Accepted With Change",
                "PART" => "Partially Accepted",
                _ => "Unknown Status"
            };
        }

        public static bool IsSuccessStatus(this string status)
        {
            var successStatuses = new[] { "ACSP", "ACCC", "ACWC", "PART" };
            return successStatuses.Contains(status.ToUpperInvariant());
        }

        public static bool IsFailureStatus(this string status)
        {
            var failureStatuses = new[] { "RJCT", "CANC" };
            return failureStatuses.Contains(status.ToUpperInvariant());
        }
    }
}
