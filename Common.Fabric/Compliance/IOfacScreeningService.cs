using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    /// <summary>Raised when OFAC screening could not be completed, so no clearance may be inferred.</summary>
    public class OfacScreeningUnavailableException : Exception
    {
        public OfacScreeningUnavailableException(string message) : base(message) { }

        public OfacScreeningUnavailableException(string message, Exception innerException)
            : base(message, innerException) { }
    }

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

                _logger.LogError("OFAC exact match returned {StatusCode} for {EntityName}", response.StatusCode, entity?.Name);
                throw new OfacScreeningUnavailableException(
                    $"OFAC exact-match screening returned {(int)response.StatusCode}; screening result is unknown.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC exact match screening unavailable for {EntityName}", entity?.Name);
                throw new OfacScreeningUnavailableException(
                    "OFAC exact-match screening is unavailable; screening result is unknown.", ex);
            }
        }

        public async Task<List<FuzzyMatchResult>> PerformFuzzyMatchAsync(EntityInfo entity, double threshold, CancellationToken ct = default)
        {
            _logger.LogInformation("Performing OFAC fuzzy match screening for entity: {EntityName} with threshold {Threshold}", entity?.Name, threshold);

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

                _logger.LogError("OFAC fuzzy match returned {StatusCode} for {EntityName}", response.StatusCode, entity?.Name);
                throw new OfacScreeningUnavailableException(
                    $"OFAC fuzzy-match screening returned {(int)response.StatusCode}; screening result is unknown.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC fuzzy match screening unavailable for {EntityName}", entity?.Name);
                throw new OfacScreeningUnavailableException(
                    "OFAC fuzzy-match screening is unavailable; screening result is unknown.", ex);
            }
        }

        public async Task<List<AliasMatchResult>> PerformAliasMatchAsync(EntityInfo entity, CancellationToken ct = default)
        {
            _logger.LogInformation("Performing OFAC alias match screening for entity: {EntityName}", entity?.Name);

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

                _logger.LogError("OFAC alias match returned {StatusCode} for {EntityName}", response.StatusCode, entity?.Name);
                throw new OfacScreeningUnavailableException(
                    $"OFAC alias-match screening returned {(int)response.StatusCode}; screening result is unknown.");
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "OFAC alias match screening unavailable for {EntityName}", entity?.Name);
                throw new OfacScreeningUnavailableException(
                    "OFAC alias-match screening is unavailable; screening result is unknown.", ex);
            }
        }
    }
}
