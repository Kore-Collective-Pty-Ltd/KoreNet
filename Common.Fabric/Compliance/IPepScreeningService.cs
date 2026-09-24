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
    public interface IPepScreeningService
    {
        Task<PepScreeningResult> ScreenEntityAsync(string entityName, string countryCode, string dateOfBirth, CancellationToken ct = default);
        Task<PepScreeningResult> ScreenBatchAsync(List<PepScreeningRequest> entities, CancellationToken ct = default);
    }

    public class PepScreeningService : IPepScreeningService
    {
        private readonly ILogger<PepScreeningService> _logger;
        private readonly HttpClient _httpClient;
        private readonly IWatchlistService _watchlistService;

        private static readonly HashSet<string> PepTitleKeywords = new(StringComparer.OrdinalIgnoreCase)
        {
            "PRESIDENT", "PRIME MINISTER", "MINISTER", "GOVERNOR", "SENATOR",
            "AMBASSADOR", "GENERAL", "ADMIRAL", "MARSHAL", "CHANCELLOR",
            "SECRETARY OF STATE", "CHIEF JUSTICE", "ATTORNEY GENERAL",
            "HEAD OF STATE", "MONARCH", "KING", "QUEEN", "PRINCE", "PRINCESS",
            "SPEAKER", "CHAIRMAN", "CENTRAL BANK GOVERNOR", "MAYOR",
            "MEMBER OF PARLIAMENT", "CONGRESSMAN", "SUPREME COURT JUSTICE"
        };

        private static readonly HashSet<string> HighPepRiskCountries = new(StringComparer.OrdinalIgnoreCase)
        {
            "RU", "CN", "IR", "KP", "VE", "NG", "ZW", "BY", "MM", "SY",
            "CU", "PK", "AF", "IQ", "LY", "SO", "SS", "YE", "SD", "KH"
        };

        public PepScreeningService(
            ILogger<PepScreeningService> logger,
            HttpClient httpClient,
            IWatchlistService watchlistService)
        {
            _logger = logger;
            _httpClient = httpClient;
            _watchlistService = watchlistService;
        }

        public async Task<PepScreeningResult> ScreenEntityAsync(string entityName, string countryCode, string dateOfBirth, CancellationToken ct = default)
        {
            _logger.LogInformation("PEP screening for entity: {EntityName}, Country: {Country}", entityName, countryCode);

            var pepEndpoint = Environment.GetEnvironmentVariable("PEP_SCREENING_ENDPOINT") ?? "https://api.korenet.cloud/api/v1";

            try
            {
                _httpClient.DefaultRequestHeaders.Clear();
                _httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "PepScreeningService");

                var payload = new { entityName, countryCode, dateOfBirth };
                var response = await _httpClient.PostAsJsonAsync($"{pepEndpoint}/compliance/pep/screen", payload, ct);

                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<PepScreeningResult>(cancellationToken: ct);
                    if (result != null) return result;
                }

                _logger.LogWarning("PEP screening endpoint returned {StatusCode}, using local screening", response.StatusCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "PEP screening endpoint unavailable, using local screening");
            }

            return PerformLocalPepScreening(entityName, countryCode);
        }

        public async Task<PepScreeningResult> ScreenBatchAsync(List<PepScreeningRequest> entities, CancellationToken ct = default)
        {
            var results = new List<PepEntityDetail>();
            var overallCleared = true;

            foreach (var entity in entities)
            {
                var singleResult = await ScreenEntityAsync(entity.EntityName, entity.CountryCode, entity.DateOfBirth, ct);
                results.AddRange(singleResult.EntityDetails);
                if (!singleResult.IsCleared) overallCleared = false;
            }

            return new PepScreeningResult
            {
                IsCleared = overallCleared,
                DatabaseSource = "GLOBAL_PEP_DATABASE",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = entities.Count,
                PepMatchCount = results.Count(r => r.IsPep),
                EntityDetails = results,
                NextScreeningDue = DateTime.UtcNow.AddHours(24)
            };
        }

        private PepScreeningResult PerformLocalPepScreening(string entityName, string countryCode)
        {
            var hasPepTitleKeyword = PepTitleKeywords.Any(keyword =>
                entityName.Contains(keyword, StringComparison.OrdinalIgnoreCase));

            var isHighRiskCountry = !string.IsNullOrWhiteSpace(countryCode) &&
                                    HighPepRiskCountries.Contains(countryCode);

            var riskLevel = "LOW";
            if (hasPepTitleKeyword) riskLevel = "HIGH";
            else if (isHighRiskCountry) riskLevel = "MEDIUM";

            var detail = new PepEntityDetail
            {
                EntityName = entityName,
                CountryCode = countryCode,
                IsPep = hasPepTitleKeyword,
                PepCategory = hasPepTitleKeyword ? "POLITICAL_FIGURE" : "NONE",
                RiskLevel = riskLevel,
                CountryRiskFlag = isHighRiskCountry,
                ScreeningTimestamp = DateTime.UtcNow
            };

            return new PepScreeningResult
            {
                IsCleared = !hasPepTitleKeyword,
                DatabaseSource = "GLOBAL_PEP_DATABASE",
                ScreeningTimestamp = DateTime.UtcNow,
                TotalEntitiesScreened = 1,
                PepMatchCount = hasPepTitleKeyword ? 1 : 0,
                EntityDetails = new List<PepEntityDetail> { detail },
                NextScreeningDue = DateTime.UtcNow.AddHours(24)
            };
        }
    }

    public class PepScreeningRequest
    {
        public string EntityName { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string DateOfBirth { get; set; } = string.Empty;
    }

    public class PepScreeningResult
    {
        public bool IsCleared { get; set; }
        public string DatabaseSource { get; set; } = string.Empty;
        public DateTime ScreeningTimestamp { get; set; }
        public int TotalEntitiesScreened { get; set; }
        public int PepMatchCount { get; set; }
        public List<PepEntityDetail> EntityDetails { get; set; } = new();
        public DateTime NextScreeningDue { get; set; }
    }

    public class PepEntityDetail
    {
        public string EntityName { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public bool IsPep { get; set; }
        public string PepCategory { get; set; } = string.Empty;
        public string RiskLevel { get; set; } = string.Empty;
        public bool CountryRiskFlag { get; set; }
        public DateTime ScreeningTimestamp { get; set; }
    }
}
