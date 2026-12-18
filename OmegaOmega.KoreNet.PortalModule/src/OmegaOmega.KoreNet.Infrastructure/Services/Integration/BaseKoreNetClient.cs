using System;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;

namespace OmegaOmega.KoreNet.Infrastructure.Services.Integration
{
    public abstract class BaseKoreNetClient
    {
        protected readonly HttpClient HttpClient;
        protected readonly ILogger Logger;
        protected readonly KoreNetOptions Options;
        protected readonly string LickHmacKey;

        protected BaseKoreNetClient(
            HttpClient httpClient,
            ILogger logger,
            IOptions<KoreNetOptions> options)
        {
            HttpClient = httpClient;
            Logger = logger;
            Options = options.Value;
            // PRODUCTION ENFORCEMENT: LICK HMAC key must be configured
            LickHmacKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") 
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: KORE_LICK_HMAC_KEY environment variable must be configured."); // Production: operation guard
            
            HttpClient.BaseAddress = new Uri(Options.Api?.BaseUrl ?? "https://api.korenet.cloud/api/v1");
            HttpClient.DefaultRequestHeaders.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
        }

        protected HttpRequestMessage CreateAuthenticatedRequest(HttpMethod method, string path, object? body = null)
        {
            // Leading-slash paths are absolute and drop the BaseAddress /api/v1 segment;
            // normalize so every request lands under /api/v1 on the API host.
            var normalizedPath = path.StartsWith("/api/", StringComparison.OrdinalIgnoreCase)
                ? path
                : "/api/v1" + (path.StartsWith("/") ? path : "/" + path);
            var request = new HttpRequestMessage(method, normalizedPath);
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var bodyJson = body != null ? JsonSerializer.Serialize(body, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase }) : "";
            var signature = GenerateLickSignature(bodyJson, timestamp);
            
            request.Headers.Add("x-lick-ts", timestamp);
            request.Headers.Add("x-lick-sig", signature);
            request.Headers.Add("x-sentinel-trace", $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
            request.Headers.Add("x-krpt-route", "omega-portal");
            
            var jwtToken = Environment.GetEnvironmentVariable("KORENET_JWT_TOKEN");
            if (!string.IsNullOrEmpty(jwtToken))
            {
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", jwtToken);
            }
            
            if (body != null)
            {
                request.Content = JsonContent.Create(body, options: new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase });
            }
            
            return request;
        }

        protected string GenerateLickSignature(string body, string timestamp)
        {
            // Must match Common.Fabric.Security.LickHmac.ComputeHexHmac:
            // HMAC-SHA256 hex over (canonicalJson + "\n" + timestamp).
            var canonical = CanonicalizeJson(body);
            var dataToSign = canonical + "\n" + timestamp;
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(LickHmacKey));
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private static string CanonicalizeJson(string bodyJson)
        {
            if (string.IsNullOrWhiteSpace(bodyJson))
                return string.Empty;
            try
            {
                using var doc = JsonDocument.Parse(bodyJson);
                return JsonSerializer.Serialize(doc.RootElement, new JsonSerializerOptions
                {
                    WriteIndented = false,
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                });
            }
            catch
            {
                return bodyJson.Trim();
            }
        }

        protected async Task<T?> GetAsync<T>(string path, CancellationToken ct = default) where T : class
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Get, path);
                var response = await HttpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    return await response.Content.ReadFromJsonAsync<T>(cancellationToken: ct);
                }
                
                Logger.LogWarning("GET {Path} returned {StatusCode}", path, response.StatusCode);
                return null;
            }
            catch (Exception ex)
            {
                Logger.LogError(ex, "Failed to GET {Path}", path);
                return null;
            }
        }

        protected async Task<TResponse?> PostAsync<TRequest, TResponse>(string path, TRequest body, CancellationToken ct = default) 
            where TResponse : class
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Post, path, body);
                var response = await HttpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    return await response.Content.ReadFromJsonAsync<TResponse>(cancellationToken: ct);
                }
                
                Logger.LogWarning("POST {Path} returned {StatusCode}", path, response.StatusCode);
                return null;
            }
            catch (Exception ex)
            {
                Logger.LogError(ex, "Failed to POST {Path}", path);
                return null;
            }
        }

        protected async Task<TResponse?> PutAsync<TRequest, TResponse>(string path, TRequest body, CancellationToken ct = default) 
            where TResponse : class
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Put, path, body);
                var response = await HttpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    return await response.Content.ReadFromJsonAsync<TResponse>(cancellationToken: ct);
                }
                
                Logger.LogWarning("PUT {Path} returned {StatusCode}", path, response.StatusCode);
                return null;
            }
            catch (Exception ex)
            {
                Logger.LogError(ex, "Failed to PUT {Path}", path);
                return null;
            }
        }

        protected async Task<TResponse?> DeleteAsync<TResponse>(string path, CancellationToken ct = default) 
            where TResponse : class
        {
            try
            {
                var request = CreateAuthenticatedRequest(HttpMethod.Delete, path);
                var response = await HttpClient.SendAsync(request, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    return await response.Content.ReadFromJsonAsync<TResponse>(cancellationToken: ct);
                }
                
                Logger.LogWarning("DELETE {Path} returned {StatusCode}", path, response.StatusCode);
                return null;
            }
            catch (Exception ex)
            {
                Logger.LogError(ex, "Failed to DELETE {Path}", path);
                return null;
            }
        }
    }
}
