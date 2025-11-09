using KoreNet.API.Models.ISO20022;
using Common.Fabric.Audit;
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

        private static readonly Dictionary<string, GpiTrackingInfo> TrackingCache = new();

        public SwiftGpiTrackerService(
            ILogger<SwiftGpiTrackerService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("SwiftGpi");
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
                if (TrackingCache.TryGetValue(uetr, out var cachedInfo))
                {
                    _logger.LogInformation("Retrieved cached tracking info for UETR: {UETR}", uetr);
                    return cachedInfo;
                }

                var gpiApiUrl = _configuration["SwiftGpi:ApiUrl"] ?? "https://gpi-tracker.swift.com/api/v1";
                var apiKey = _configuration["SwiftGpi:ApiKey"];

                if (string.IsNullOrWhiteSpace(apiKey))
                {
                    var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                    if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                    {
                        _logger.LogError("SWIFT gpi API key not configured and KORENET_DEMO_ACK not set");
                        throw new InvalidOperationException(
                            "SWIFT gpi API key is required for production tracking. " +
                            "Configure SwiftGpi:ApiKey in appsettings.json or set KORENET_DEMO_ACK=yes for simulation mode.");
                    }
                    
                    _logger.LogWarning("⚠️ SIMULATION MODE - SWIFT gpi API key not configured, returning simulated tracking data");
                    return await GetSimulatedTrackingInfoAsync(uetr);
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
                        TrackingCache[uetr] = trackingInfo;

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
                    _logger.LogWarning("Failed to retrieve gpi tracking info for UETR: {UETR}, Status: {StatusCode}", 
                        uetr, response.StatusCode);
                    
                    var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                    if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                    {
                        _logger.LogError("SWIFT gpi API returned error and KORENET_DEMO_ACK not set");
                        return null;
                    }
                    
                    _logger.LogWarning("⚠️ SIMULATION MODE - SWIFT gpi API failed, returning simulated tracking data");
                    return await GetSimulatedTrackingInfoAsync(uetr);
                }

                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error tracking payment with UETR: {UETR}", uetr);
                
                var ackEnvVar = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK");
                if (string.IsNullOrEmpty(ackEnvVar) || !ackEnvVar.Equals("yes", StringComparison.OrdinalIgnoreCase))
                {
                    throw;
                }
                
                _logger.LogWarning("⚠️ SIMULATION MODE - Exception occurred, returning simulated tracking data");
                return await GetSimulatedTrackingInfoAsync(uetr);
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
                var apiKey = _configuration["SwiftGpi:ApiKey"];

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
                catch (Exception ex)
                {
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

            return await TrackPaymentAsync(uetr);
        }

        private bool IsFinalStatus(string status)
        {
            var finalStatuses = new[] { "ACCC", "RJCT", "CANC" };
            return finalStatuses.Contains(status.ToUpperInvariant());
        }

        private async Task<GpiTrackingInfo> GetSimulatedTrackingInfoAsync(string uetr)
        {
            await Task.CompletedTask;

            var simulatedInfo = new GpiTrackingInfo
            {
                UETR = uetr,
                Status = "ACSP", // Accepted Settlement In Process
                LastUpdated = DateTime.UtcNow,
                StatusHistory = new List<GpiStatusUpdate>
                {
                    new GpiStatusUpdate
                    {
                        Status = "ACSP",
                        Timestamp = DateTime.UtcNow.AddMinutes(-5),
                        BIC = "KORENETVXXX",
                        Message = "⚠️ SIMULATION MODE - Payment initiated by KoreNet"
                    },
                    new GpiStatusUpdate
                    {
                        Status = "PDNG",
                        Timestamp = DateTime.UtcNow.AddMinutes(-10),
                        BIC = "KORENETVXXX",
                        Message = "⚠️ SIMULATION MODE - Payment validation in progress"
                    }
                }
            };

            TrackingCache[uetr] = simulatedInfo;
            return simulatedInfo;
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
