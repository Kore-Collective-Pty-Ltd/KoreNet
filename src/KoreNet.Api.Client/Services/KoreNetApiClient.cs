using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging;

namespace KoreNet.Services
{
    public interface IKoreNetApiClient
    {
        Task<T> GetAsync<T>(string endpoint, CancellationToken cancellationToken = default);
        Task<T> PostAsync<T>(string endpoint, object data, CancellationToken cancellationToken = default);
        Task<bool> HealthCheckAsync(string service, CancellationToken cancellationToken = default);
    }

    public class KoreNetApiClient : IKoreNetApiClient
    {
        private readonly HttpClient _httpClient;
        private readonly Configuration.KoreNetApiConfiguration _config;
        private readonly ILogger<KoreNetApiClient> _logger;

        public KoreNetApiClient(
            HttpClient httpClient, 
            IOptions<Configuration.KoreNetApiConfiguration> config,
            ILogger<KoreNetApiClient> logger)
        {
            _httpClient = httpClient;
            _config = config.Value;
            _logger = logger;
            
            ConfigureHttpClient();
        }

        private void ConfigureHttpClient()
        {
            _httpClient.Timeout = TimeSpan.FromSeconds(_config.Timeout.DefaultTimeoutSeconds);
            
            // Add client certificate if using certificate authentication
            if (_config.Authentication.Type == "ClientCertificate")
            {
                var certificate = GetClientCertificate();
                if (certificate != null)
                {
                    var handler = new HttpClientHandler();
                    handler.ClientCertificates.Add(certificate);
                }
            }
        }

        private X509Certificate2? GetClientCertificate()
        {
            try
            {
                using var store = new X509Store(StoreName.My, StoreLocation.CurrentUser);
                store.Open(OpenFlags.ReadOnly);
                
                // Try primary certificate first
                var certs = store.Certificates.Find(
                    X509FindType.FindBySubjectName, 
                    _config.Authentication.PrimaryCertificate, 
                    false);
                
                if (certs.Count > 0)
                {
                    _logger.LogInformation("Using primary certificate for authentication");
                    return certs[0];
                }
                
                // Fallback to VIP certificate
                certs = store.Certificates.Find(
                    X509FindType.FindBySubjectName, 
                    _config.Authentication.VIPCertificate, 
                    false);
                
                if (certs.Count > 0)
                {
                    _logger.LogInformation("Using VIP certificate for authentication");
                    return certs[0];
                }
                
                _logger.LogWarning("No suitable client certificate found");
                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving client certificate");
                return null;
            }
        }

        public async Task<T> GetAsync<T>(string endpoint, CancellationToken cancellationToken = default)
        {
            try
            {
                if (_config.Logging.LogApiRequests)
                    _logger.LogInformation("GET request to: {Endpoint}", endpoint);
                
                var response = await _httpClient.GetAsync(endpoint, cancellationToken);
                response.EnsureSuccessStatusCode();
                
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                return JsonSerializer.Deserialize<T>(content) ?? throw new InvalidOperationException("Deserialization returned null"); // Production: operation guard
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in GET request to {Endpoint}", endpoint);
                throw;
            }
        }

        public async Task<T> PostAsync<T>(string endpoint, object data, CancellationToken cancellationToken = default)
        {
            try
            {
                if (_config.Logging.LogApiRequests)
                    _logger.LogInformation("POST request to: {Endpoint}", endpoint);
                
                var json = JsonSerializer.Serialize(data);
                var content = new StringContent(json, Encoding.UTF8, "application/json");
                
                var response = await _httpClient.PostAsync(endpoint, content, cancellationToken);
                response.EnsureSuccessStatusCode();
                
                var responseContent = await response.Content.ReadAsStringAsync(cancellationToken);
                return JsonSerializer.Deserialize<T>(responseContent) ?? throw new InvalidOperationException("Deserialization returned null"); // Production: operation guard
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in POST request to {Endpoint}", endpoint);
                throw;
            }
        }

        public async Task<bool> HealthCheckAsync(string service, CancellationToken cancellationToken = default)
        {
            try
            {
                var endpoint = service.ToLower() switch
                {
                    "keymanagement" => $"{_config.BaseUrls.KeyManagement}/health",
                    "authentication" => $"{_config.BaseUrls.Authentication}/health",
                    "identity" => $"{_config.BaseUrls.Identity}/health",
                    "lickverification" => $"{_config.BaseUrls.LickVerification}/health",
                    "openbanking" => $"{_config.BaseUrls.OpenBanking}/health",
                    _ => throw new ArgumentException($"Unknown service: {service}")
                };
                
                var response = await _httpClient.GetAsync(endpoint, cancellationToken);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Health check failed for service: {Service}", service);
                return false;
            }
        }
    }
}