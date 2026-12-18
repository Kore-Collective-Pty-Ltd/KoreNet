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
        private readonly SemaphoreSlim _tokenLock = new(1, 1);
        private string? _oauthToken;
        private DateTimeOffset _oauthTokenExpiry = DateTimeOffset.MinValue;

        private string? ConfigOrEnv(params string[] keys)
        {
            foreach (var key in keys)
            {
                var v = _configuration[key];
                if (!string.IsNullOrWhiteSpace(v)) return v;
                v = Environment.GetEnvironmentVariable(key.Replace(':', '_'))
                  ?? Environment.GetEnvironmentVariable(key.Replace(":", "__"))
                  ?? Environment.GetEnvironmentVariable(key.Replace(':', '-').ToLowerInvariant());
                if (!string.IsNullOrWhiteSpace(v)) return v;
            }
            return null;
        }

        private string BuildTrackerUrl(string uetr)
        {
            var baseTemplate = ConfigOrEnv("SwiftGpi:BaseUrl", "GPI_TRACKER_BASE_URL", "gpi-tracker-base-url");
            if (!string.IsNullOrWhiteSpace(baseTemplate))
            {
                if (baseTemplate.Contains("{uetr}", StringComparison.OrdinalIgnoreCase))
                    return System.Text.RegularExpressions.Regex.Replace(baseTemplate, "\\{uetr\\}", uetr, System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                return baseTemplate.TrimEnd('/') + "/" + uetr;
            }
            var legacy = ConfigOrEnv("SwiftGpi:ApiUrl") ?? "https://gpi-tracker.swift.com/api/v1";
            return $"{legacy}/payments/{uetr}";
        }

        private async Task<string> ResolveBearerTokenAsync()
        {
            var consumerKey = ConfigOrEnv("SwiftGpi:ConsumerKey", "SWIFT_GPI_CONSUMER_KEY");
            var consumerSecret = ConfigOrEnv("SwiftGpi:ConsumerSecret", "SWIFT_GPI_CONSUMER_SECRET");
            if (!string.IsNullOrWhiteSpace(consumerKey) && !string.IsNullOrWhiteSpace(consumerSecret))
            {
                return await AcquireOAuthTokenAsync(consumerKey, consumerSecret);
            }
            var staticKey = ConfigOrEnv("SwiftGpi:ApiKey", "SWIFT_GPI_API_KEY");
            if (string.IsNullOrWhiteSpace(staticKey))
            {
                throw new InvalidOperationException(
                    "PRODUCTION ERROR: SWIFT gpi credentials are required for payment tracking. " +
                    "Configure either the OAuth pair SwiftGpi:ConsumerKey/SwiftGpi:ConsumerSecret " +
                    "(SWIFT_GPI_CONSUMER_KEY/SWIFT_GPI_CONSUMER_SECRET) or a static SwiftGpi:ApiKey. " +
                    "Simulation mode is NOT allowed in production.");
            }
            return staticKey;
        }

        private async Task<string> AcquireOAuthTokenAsync(string consumerKey, string consumerSecret)
        {
            if (_oauthToken != null && DateTimeOffset.UtcNow < _oauthTokenExpiry)
                return _oauthToken;
            await _tokenLock.WaitAsync();
            try
            {
                if (_oauthToken != null && DateTimeOffset.UtcNow < _oauthTokenExpiry)
                    return _oauthToken;
                var tokenUrl = ConfigOrEnv("SwiftGpi:TokenUrl", "SWIFT_GPI_TOKEN_URL")
                    ?? "https://api.swift.com/oauth2/v1/oauth/token";
                using var req = new HttpRequestMessage(HttpMethod.Post, tokenUrl);
                var basic = Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes($"{consumerKey}:{consumerSecret}"));
                req.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Basic", basic);
                req.Content = new FormUrlEncodedContent(new[] { new KeyValuePair<string, string>("grant_type", "client_credentials") });
                using var resp = await _httpClient.SendAsync(req);
                var body = await resp.Content.ReadAsStringAsync();
                if (!resp.IsSuccessStatusCode)
                {
                    _logger.LogError("SWIFT gpi OAuth token acquisition failed: {StatusCode}", resp.StatusCode);
                    await _auditTrail.LogAsync("SwiftGpiOAuthTokenFailed", new { statusCode = resp.StatusCode });
                    throw new InvalidOperationException($"SWIFT gpi OAuth token acquisition failed with {(int)resp.StatusCode}; credential material is rejected by SWIFT.");
                }
                using var doc = JsonDocument.Parse(body);
                var token = doc.RootElement.GetProperty("access_token").GetString();
                var expiresIn = doc.RootElement.TryGetProperty("expires_in", out var exp) && exp.TryGetInt32(out var secs) ? secs : 3600;
                if (string.IsNullOrWhiteSpace(token))
                    throw new InvalidOperationException("SWIFT gpi OAuth token endpoint returned no access_token.");
                _oauthToken = token;
                _oauthTokenExpiry = DateTimeOffset.UtcNow.AddSeconds(expiresIn - 60);
                await _auditTrail.LogAsync("SwiftGpiOAuthTokenAcquired", new { expiresIn });
                return token;
            }
            finally
            {
                _tokenLock.Release();
            }
        }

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

                var apiKey = await ResolveBearerTokenAsync();
                var requestUrl = BuildTrackerUrl(uetr);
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
                string apiKey;
                try
                {
                    apiKey = await ResolveBearerTokenAsync();
                }
                catch (InvalidOperationException)
                {
                    _logger.LogWarning("SWIFT gpi credentials not configured, callback registration skipped");
                    return false;
                }

                var requestUrl = BuildTrackerUrl(uetr) + "/callbacks";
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
