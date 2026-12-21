using System.Text;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface ISentinelIntegrationService
    {
        Task<T> GetAsync<T>(string endpoint);
        Task<T> PostAsync<T>(string endpoint, object data);
        Task<T> PutAsync<T>(string endpoint, object data);
        Task<bool> DeleteAsync(string endpoint);
    }

    public class SentinelIntegrationService : ISentinelIntegrationService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<SentinelIntegrationService> _logger;
        private readonly string _baseUrl;
        private readonly int _timeout;
        private readonly int _retryAttempts;

        public SentinelIntegrationService(
            HttpClient httpClient,
            IConfiguration configuration,
            ILogger<SentinelIntegrationService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _logger = logger;

            _baseUrl = _configuration["SentinelServices:BaseUrl"] ?? "https://sentinel-api.korenet.cloud";
            _timeout = _configuration.GetValue<int>("SentinelServices:Timeout", 30);
            _retryAttempts = _configuration.GetValue<int>("SentinelServices:RetryAttempts", 3);

            _httpClient.BaseAddress = new Uri(_baseUrl);
            _httpClient.Timeout = TimeSpan.FromSeconds(_timeout);
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "KoreNet-API/1.0");
            var bearer = Environment.GetEnvironmentVariable("SENTINEL_BEARER") 
                         ?? _configuration["SentinelServices:Bearer"];
            if (!string.IsNullOrWhiteSpace(bearer))
            {
                _httpClient.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", bearer);
            }
        }

        public async Task<T> GetAsync<T>(string endpoint)
        {
            return await ExecuteWithRetryAsync<T>(async () =>
            {
                var response = await _httpClient.GetAsync(endpoint);
                response.EnsureSuccessStatusCode();
                var content = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<T>(content, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });
            });
        }

        public async Task<T> PostAsync<T>(string endpoint, object data)
        {
            return await ExecuteWithRetryAsync<T>(async () =>
            {
                var json = JsonSerializer.Serialize(data);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync(endpoint, content);
                response.EnsureSuccessStatusCode();
                var responseContent = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<T>(responseContent, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });
            });
        }

        public async Task<T> PutAsync<T>(string endpoint, object data)
        {
            return await ExecuteWithRetryAsync<T>(async () =>
            {
                var json = JsonSerializer.Serialize(data);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PutAsync(endpoint, content);
                response.EnsureSuccessStatusCode();
                var responseContent = await response.Content.ReadAsStringAsync();
                return JsonSerializer.Deserialize<T>(responseContent, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });
            });
        }

        public async Task<bool> DeleteAsync(string endpoint)
        {
            return await ExecuteWithRetryAsync<bool>(async () =>
            {
                var response = await _httpClient.DeleteAsync(endpoint);
                response.EnsureSuccessStatusCode();
                return true;
            });
        }

        private async Task<T> ExecuteWithRetryAsync<T>(Func<Task<T>> operation)
        {
            Exception lastException = null;

            for (int attempt = 1; attempt <= _retryAttempts; attempt++)
            {
                try
                {
                    return await operation();
                }
                catch (Exception ex)
                {
                    lastException = ex;
                    _logger.LogWarning($"Sentinel API call failed (attempt {attempt}/{_retryAttempts}): {ex.Message}");

                    if (attempt < _retryAttempts)
                    {
                        var delay = TimeSpan.FromSeconds(Math.Pow(2, attempt));
                        await Task.Delay(delay);
                    }
                }
            }

            _logger.LogError($"Sentinel API call failed after {_retryAttempts} attempts: {lastException?.Message}");
            throw lastException ?? new Exception("Unknown error occurred during Sentinel API call");
        }
    }
}
