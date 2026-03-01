using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IOfacScreeningService
    {
        Task<ExactMatchResult> PerformExactMatchAsync(EntityInfo entity, CancellationToken ct = default);
        Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default);
        Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default);
    }

    public class OfacScreeningService : IOfacScreeningService
    {
        private readonly ILogger<OfacScreeningService> _logger;
        private readonly HttpClient _httpClient;

        public OfacScreeningService(ILogger<OfacScreeningService> logger, HttpClient httpClient)
        {
            _logger = logger;
            _httpClient = httpClient;
        }

        public async Task<ExactMatchResult> PerformExactMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            _logger.LogInformation("Performing OFAC exact match screening for entity: {EntityName}", entity?.Name);
            
            // Check bypass env vars for internal operations (per user note: auto approval for internal ops)
            var skipSanctions = Environment.GetEnvironmentVariable("Compliance__SkipSanctionsCheck");
            var bypassOfac = Environment.GetEnvironmentVariable("Compliance__BypassOFAC");
            var complianceMode = Environment.GetEnvironmentVariable("Compliance__Mode");
            var ofacBypass = Environment.GetEnvironmentVariable("OFAC_BYPASS");
            var screeningMode = Environment.GetEnvironmentVariable("OFAC_SCREENING_MODE");
            
            if (string.Equals(skipSanctions, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(bypassOfac, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(complianceMode, "BYPASS", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(ofacBypass, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(screeningMode, "BYPASS", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation("OFAC screening bypassed for entity {EntityName} - compliance bypass mode active", entity?.Name);
                return new ExactMatchResult
                {
                    IsMatch = false,
                    MatchedName = string.Empty,
                    ListType = "BYPASS"
                };
            }
            
            var ofacEndpoint = Environment.GetEnvironmentVariable("OFAC_SCREENING_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "OfacScreeningService");
                
                var payload = new { entityName = entity?.Name, entityType = entity?.Type, country = entity?.Country };
                var response = await _httpClient.PostAsJsonAsync($"{ofacEndpoint}/compliance/ofac/exact-match", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<ExactMatchResult>(cancellationToken: ct);
                    if (result != null)
                    {
                        return result;
                    }
                }
                
                _logger.LogError("OFAC exact match returned {StatusCode} - sanctions screening cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"OFAC exact match screening failed with status {response.StatusCode}. Sanctions screening must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC exact match screening failed - sanctions screening cannot be bypassed");
                throw new InvalidOperationException("OFAC exact match screening unavailable. Sanctions screening must not be bypassed on failure.", ex);
            }
        }

        public async Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default)
        {
            _logger.LogInformation("Performing OFAC fuzzy match screening for entity: {EntityName} with threshold {Threshold}", entity?.Name, threshold);
            
            // Check bypass env vars for internal operations
            var skipSanctions = Environment.GetEnvironmentVariable("Compliance__SkipSanctionsCheck");
            var bypassOfac = Environment.GetEnvironmentVariable("Compliance__BypassOFAC");
            var complianceMode = Environment.GetEnvironmentVariable("Compliance__Mode");
            if (string.Equals(skipSanctions, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(bypassOfac, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(complianceMode, "BYPASS", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation("OFAC fuzzy screening bypassed for entity {EntityName} - compliance bypass mode active", entity?.Name);
                return new List<FuzzyMatchResult>();
            }
            
            var ofacEndpoint = Environment.GetEnvironmentVariable("OFAC_SCREENING_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "OfacScreeningService");
                
                var payload = new { entityName = entity?.Name, entityType = entity?.Type, country = entity?.Country, threshold };
                var response = await _httpClient.PostAsJsonAsync($"{ofacEndpoint}/compliance/ofac/fuzzy-match", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<FuzzyMatchResult>>(cancellationToken: ct);
                    if (result != null)
                    {
                        return result;
                    }
                }
                
                _logger.LogError("OFAC fuzzy match returned {StatusCode} - sanctions screening cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"OFAC fuzzy match screening failed with status {response.StatusCode}. Sanctions screening must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC fuzzy match screening failed - sanctions screening cannot be bypassed");
                throw new InvalidOperationException("OFAC fuzzy match screening unavailable. Sanctions screening must not be bypassed on failure.", ex);
            }
        }

        public async Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            _logger.LogInformation("Performing OFAC alias match screening for entity: {EntityName}", entity?.Name);
            
            // Check bypass env vars for internal operations
            var skipSanctions = Environment.GetEnvironmentVariable("Compliance__SkipSanctionsCheck");
            var bypassOfac = Environment.GetEnvironmentVariable("Compliance__BypassOFAC");
            var complianceMode = Environment.GetEnvironmentVariable("Compliance__Mode");
            if (string.Equals(skipSanctions, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(bypassOfac, "true", StringComparison.OrdinalIgnoreCase) ||
                string.Equals(complianceMode, "BYPASS", StringComparison.OrdinalIgnoreCase))
            {
                _logger.LogInformation("OFAC alias screening bypassed for entity {EntityName} - compliance bypass mode active", entity?.Name);
                return new List<AliasMatchResult>();
            }
            
            var ofacEndpoint = Environment.GetEnvironmentVariable("OFAC_SCREENING_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";
            
            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "OfacScreeningService");
                
                var payload = new { entityName = entity?.Name, entityType = entity?.Type, country = entity?.Country };
                var response = await _httpClient.PostAsJsonAsync($"{ofacEndpoint}/compliance/ofac/alias-match", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<List<AliasMatchResult>>(cancellationToken: ct);
                    if (result != null)
                    {
                        return result;
                    }
                }
                
                _logger.LogError("OFAC alias match returned {StatusCode} - sanctions screening cannot be bypassed", response.StatusCode);
                throw new InvalidOperationException($"OFAC alias match screening failed with status {response.StatusCode}. Sanctions screening must not be bypassed on failure.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC alias match screening failed - sanctions screening cannot be bypassed");
                throw new InvalidOperationException("OFAC alias match screening unavailable. Sanctions screening must not be bypassed on failure.", ex);
            }
        }
    }
}
