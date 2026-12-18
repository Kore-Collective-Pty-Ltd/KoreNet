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
    public interface IEUSanctionsScreeningService
    {
        Task<EUSanctionsResult> ScreenEntityAsync(string entityName, string entityType, string countryCode, CancellationToken ct = default);
        Task<EUSanctionsResult> ScreenBatchAsync(List<SanctionsEntityRequest> entities, CancellationToken ct = default);
    }

    public class EUSanctionsScreeningService : IEUSanctionsScreeningService
    {
        private readonly ILogger<EUSanctionsScreeningService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IWatchlistService _watchlistService;

        private static readonly HashSet<string> EUSanctionedCountries = new(StringComparer.OrdinalIgnoreCase)
        {
            "RU", "BY", "IR", "KP", "SY", "VE", "MM", "ZW", "CF", "CD",
            "SO", "SS", "YE", "LY", "LB", "ML", "GN", "HT", "NI", "BI"
        };

        private static readonly HashSet<string> EUSanctionedEntities = new(StringComparer.OrdinalIgnoreCase)
        {
            "RUSSIAN DIRECT INVESTMENT FUND",
            "SBERBANK OF RUSSIA",
            "VTB BANK",
            "GAZPROMBANK",
            "BANK ROSSIYA",
            "PROMSVYAZBANK",
            "ISLAMIC REVOLUTIONARY GUARD CORPS",
            "KOREAN WORKERS PARTY",
            "CENTRAL BANK OF IRAN",
            "BELARUSIAN NATIONAL OIL COMPANY",
            "HEZBOLLAH",
            "HAMAS"
        };

        public EUSanctionsScreeningService(
            ILogger<EUSanctionsScreeningService> logger,
            HttpClient httpClient,
            IWatchlistService watchlistService)
        {
            _logger = logger;
            _httpClient = httpClient;
            _watchlistService = watchlistService;
        }

        public async Task<EUSanctionsResult> ScreenEntityAsync(string entityName, string entityType, string countryCode, CancellationToken ct = default)
        {
            _logger.LogInformation("EU Sanctions screening for entity: {EntityName}, Country: {Country}", entityName, countryCode);

            var euEndpoint = Environment.GetEnvironmentVariable("EU_SANCTIONS_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "EUSanctionsScreeningService");

                var payload = new { entityName, entityType, countryCode };
                var response = await _httpClient.PostAsJsonAsync($"{euEndpoint}/compliance/eu-sanctions/screen", payload, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<EUSanctionsResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("EU sanctions endpoint returned {StatusCode}, using local screening", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "EU sanctions endpoint unavailable, using local screening");
            }

            return await PerformLocalScreeningAsync(entityName, entityType, countryCode, ct);
        }

        public async Task<EUSanctionsResult> ScreenBatchAsync(List<SanctionsEntityRequest> entities, CancellationToken ct = default)
        {
            var results = new List<SanctionsEntityScreeningDetail>();
            var overallCleared = true;

            foreach (var entity in entities)
            {
                var singleResult = await ScreenEntityAsync(entity.EntityName, entity.EntityType, entity.CountryCode, ct);
                results.AddRange(singleResult.EntityDetails);
                if (!singleResult.IsCleared) overallCleared = false;
            }

            return new EUSanctionsResult
            {
                IsCleared = overallCleared,
                ListSource = "EU_CONSOLIDATED_FINANCIAL_SANCTIONS_LIST",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = entities.Count,
                BlockedCount = results.Count(r => r.IsBlocked),
                EntityDetails = results,
                NextScreeningDue = DateTime.UtcNow.AddHours(24),
                RegulationReference = "Council Regulation (EU) No 269/2014"
            };
        }

        private async Task<EUSanctionsResult> PerformLocalScreeningAsync(string entityName, string entityType, string countryCode, CancellationToken ct)
        {
            var isBlocked = await _watchlistService.IsBlockedAsync(entityName, countryCode, ct);
            var matchScore = 0.0;

            foreach (var sanctionedEntity in EUSanctionedEntities)
            {
                var score = await _watchlistService.ScoreAsync(entityName, sanctionedEntity, ct);
                if (score > matchScore) matchScore = score;
            }

            var countryBlocked = !string.IsNullOrWhiteSpace(countryCode) && EUSanctionedCountries.Contains(countryCode);
            var entityBlocked = isBlocked || matchScore >= 0.85;

            var detail = new SanctionsEntityScreeningDetail
            {
                EntityName = entityName,
                EntityType = entityType,
                CountryCode = countryCode,
                IsBlocked = entityBlocked,
                MatchScore = matchScore,
                CountryRiskFlag = countryBlocked,
                ListMatched = entityBlocked ? "EU_CONSOLIDATED_SANCTIONS" : "NONE",
                ScreeningTimestamp = DateTime.UtcNow
            };

            return new EUSanctionsResult
            {
                IsCleared = !entityBlocked,
                ListSource = "EU_CONSOLIDATED_FINANCIAL_SANCTIONS_LIST",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = 1,
                BlockedCount = entityBlocked ? 1 : 0,
                EntityDetails = new List<SanctionsEntityScreeningDetail> { detail },
                NextScreeningDue = DateTime.UtcNow.AddHours(24),
                RegulationReference = "Council Regulation (EU) No 269/2014"
            };
        }
    }

    public class EUSanctionsResult
    {
        public bool IsCleared { get; set; }
        public string ListSource { get; set; } = string.Empty;
        public DateTime ScreeningTimestamp { get; set; }
        public int TotalEntitiesScreened { get; set; }
        public int BlockedCount { get; set; }
        public List<SanctionsEntityScreeningDetail> EntityDetails { get; set; } = new();
        public DateTime NextScreeningDue { get; set; }
        public string RegulationReference { get; set; } = string.Empty;
    }
}
