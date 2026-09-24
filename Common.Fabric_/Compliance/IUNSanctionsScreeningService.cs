using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface IUNSanctionsScreeningService
    {
        Task<UNSanctionsResult> ScreenEntityAsync(string entityName, string entityType, string countryCode, CancellationToken ct = default);
        Task<UNSanctionsResult> ScreenBatchAsync(List<SanctionsEntityRequest> entities, CancellationToken ct = default);
    }

    public class UNSanctionsScreeningService : IUNSanctionsScreeningService
    {
        private readonly ILogger<UNSanctionsScreeningService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IWatchlistService _watchlistService;

        private static readonly HashSet<string> UNSanctionedCountries = new(StringComparer.OrdinalIgnoreCase)
        {
            "KP", "IR", "SO", "YE", "LY", "CF", "CD", "SS", "ML", "HT"
        };

        private static readonly HashSet<string> UNSanctionedEntities = new(StringComparer.OrdinalIgnoreCase)
        {
            "KOREAN WORKERS PARTY",
            "ISLAMIC REVOLUTIONARY GUARD CORPS",
            "AL-SHABAAB",
            "BOKO HARAM",
            "ISLAMIC STATE OF IRAQ AND THE LEVANT",
            "AL-QAIDA",
            "TALIBAN",
            "HOUTHI MOVEMENT",
            "HEZBOLLAH MILITARY WING"
        };

        public UNSanctionsScreeningService(
            ILogger<UNSanctionsScreeningService> logger,
            HttpClient httpClient,
            IWatchlistService watchlistService)
        {
            _logger = logger;
            _httpClient = httpClient;
            _watchlistService = watchlistService;
        }

        public async Task<UNSanctionsResult> ScreenEntityAsync(string entityName, string entityType, string countryCode, CancellationToken ct = default)
        {
            _logger.LogInformation("UN Sanctions screening for entity: {EntityName}, Country: {Country}", entityName, countryCode);

            var unEndpoint = Environment.GetEnvironmentVariable("UN_SANCTIONS_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "UNSanctionsScreeningService");

                var payload = new { entityName, entityType, countryCode };
                var response = await _httpClient.PostAsJsonAsync($"{unEndpoint}/compliance/un-sanctions/screen", payload, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<UNSanctionsResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("UN sanctions endpoint returned {StatusCode}, using local screening", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UN sanctions endpoint unavailable, using local screening");
            }

            return await PerformLocalScreeningAsync(entityName, entityType, countryCode, ct);
        }

        public async Task<UNSanctionsResult> ScreenBatchAsync(List<SanctionsEntityRequest> entities, CancellationToken ct = default)
        {
            var results = new List<SanctionsEntityScreeningDetail>();
            var overallCleared = true;

            foreach (var entity in entities)
            {
                var singleResult = await ScreenEntityAsync(entity.EntityName, entity.EntityType, entity.CountryCode, ct);
                results.AddRange(singleResult.EntityDetails);
                if (!singleResult.IsCleared) overallCleared = false;
            }

            return new UNSanctionsResult
            {
                IsCleared = overallCleared,
                ListSource = "UN_CONSOLIDATED_LIST",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = entities.Count,
                BlockedCount = results.Count(r => r.IsBlocked),
                EntityDetails = results,
                NextScreeningDue = DateTime.UtcNow.AddHours(24)
            };
        }

        private async Task<UNSanctionsResult> PerformLocalScreeningAsync(string entityName, string entityType, string countryCode, CancellationToken ct)
        {
            var isBlocked = await _watchlistService.IsBlockedAsync(entityName, countryCode, ct);
            var matchScore = 0.0;

            foreach (var sanctionedEntity in UNSanctionedEntities)
            {
                var score = await _watchlistService.ScoreAsync(entityName, sanctionedEntity, ct);
                if (score > matchScore) matchScore = score;
            }

            var countryBlocked = !string.IsNullOrWhiteSpace(countryCode) && UNSanctionedCountries.Contains(countryCode);
            var entityBlocked = isBlocked || matchScore >= 0.85;

            var detail = new SanctionsEntityScreeningDetail
            {
                EntityName = entityName,
                EntityType = entityType,
                CountryCode = countryCode,
                IsBlocked = entityBlocked,
                MatchScore = matchScore,
                CountryRiskFlag = countryBlocked,
                ListMatched = entityBlocked ? "UN_CONSOLIDATED_LIST" : "NONE",
                ScreeningTimestamp = DateTime.UtcNow
            };

            return new UNSanctionsResult
            {
                IsCleared = !entityBlocked,
                ListSource = "UN_CONSOLIDATED_LIST",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = 1,
                BlockedCount = entityBlocked ? 1 : 0,
                EntityDetails = new List<SanctionsEntityScreeningDetail> { detail },
                NextScreeningDue = DateTime.UtcNow.AddHours(24)
            };
        }
    }

    public class SanctionsEntityRequest
    {
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
    }

    public class UNSanctionsResult
    {
        public bool IsCleared { get; set; }
        public string ListSource { get; set; } = string.Empty;
        public DateTime ScreeningTimestamp { get; set; }
        public int TotalEntitiesScreened { get; set; }
        public int BlockedCount { get; set; }
        public List<SanctionsEntityScreeningDetail> EntityDetails { get; set; } = new();
        public DateTime NextScreeningDue { get; set; }
    }

    public class SanctionsEntityScreeningDetail
    {
        public string EntityName { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public bool IsBlocked { get; set; }
        public double MatchScore { get; set; }
        public bool CountryRiskFlag { get; set; }
        public string ListMatched { get; set; } = string.Empty;
        public DateTime ScreeningTimestamp { get; set; }
    }
}
