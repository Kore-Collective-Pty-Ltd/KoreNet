using KoreNet.API.Models.ISO20022;
using global::Common.Fabric.Audit;
using Microsoft.Extensions.Caching.Distributed;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IISO20022DataEnrichmentService
    {
        Task<EnrichmentResult> EnrichPaymentDataAsync(ISO20022PaymentRequest request);
        Task<BICDetails?> GetBICDetailsAsync(string bic);
        Task<CountryDetails?> GetCountryDetailsAsync(string countryCode);
        Task<CurrencyDetails?> GetCurrencyDetailsAsync(string currencyCode);
    }

    public class ISO20022DataEnrichmentService : IISO20022DataEnrichmentService
    {
        private readonly ILogger<ISO20022DataEnrichmentService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly IDistributedCache _cache;
        private static readonly DistributedCacheEntryOptions BicCacheTtl = new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static readonly JsonSerializerOptions _jsonOpts = new() { PropertyNameCaseInsensitive = true };

        // Immutable ISO lookup tables (static is appropriate here — constant reference data)
        private static readonly IReadOnlyDictionary<string, string> CountryNames = new Dictionary<string, string>
        {
            { "US", "United States" }, { "GB", "United Kingdom" }, { "DE", "Germany" }, { "FR", "France" },
            { "IT", "Italy" }, { "ES", "Spain" }, { "NL", "Netherlands" }, { "BE", "Belgium" },
            { "CH", "Switzerland" }, { "AT", "Austria" }, { "SE", "Sweden" }, { "NO", "Norway" },
            { "DK", "Denmark" }, { "FI", "Finland" }, { "ZA", "South Africa" }, { "CN", "China" },
            { "JP", "Japan" }, { "HK", "Hong Kong" }, { "SG", "Singapore" }, { "AU", "Australia" },
            { "NZ", "New Zealand" }, { "CA", "Canada" }, { "AE", "United Arab Emirates" }, { "SA", "Saudi Arabia" }
        };

        private static readonly IReadOnlyDictionary<string, (string name, string numericCode, int minorUnits)> CurrencyData =
            new Dictionary<string, (string, string, int)>
        {
            { "USD", ("US Dollar", "840", 2) }, { "EUR", ("Euro", "978", 2) }, { "GBP", ("Pound Sterling", "826", 2) },
            { "JPY", ("Yen", "392", 0) }, { "CHF", ("Swiss Franc", "756", 2) }, { "CAD", ("Canadian Dollar", "124", 2) },
            { "AUD", ("Australian Dollar", "036", 2) }, { "NZD", ("New Zealand Dollar", "554", 2) },
            { "ZAR", ("Rand", "710", 2) }, { "CNY", ("Yuan Renminbi", "156", 2) },
            { "HKD", ("Hong Kong Dollar", "344", 2) }, { "SGD", ("Singapore Dollar", "702", 2) },
            { "AED", ("UAE Dirham", "784", 2) }, { "SAR", ("Saudi Riyal", "682", 2) }
        };

        // Internal BIC reference data when ISO20022:DataEnrichment:UseSWIFTRef=false (production default).
        private static readonly IReadOnlyDictionary<string, BICDetails> InternalBicDirectory =
            new Dictionary<string, BICDetails>(StringComparer.OrdinalIgnoreCase)
        {
            ["ABNANL2A"] = new() { BIC = "ABNANL2A", InstitutionName = "ABN AMRO Bank N.V.", CountryCode = "NL", IsActive = true },
            ["ABSAZAJJ"] = new() { BIC = "ABSAZAJJ", InstitutionName = "ABSA Bank Limited", CountryCode = "ZA", IsActive = true },
            ["BARCGB22"] = new() { BIC = "BARCGB22", InstitutionName = "Barclays Bank PLC", CountryCode = "GB", IsActive = true },
            ["BKCHHKHH"] = new() { BIC = "BKCHHKHH", InstitutionName = "Bank of China (Hong Kong) Limited", CountryCode = "HK", IsActive = true },
            ["CABLZAJJ"] = new() { BIC = "CABLZAJJ", InstitutionName = "Capitec Bank Limited", CountryCode = "ZA", IsActive = true },
            ["CHASUS33"] = new() { BIC = "CHASUS33", InstitutionName = "JPMorgan Chase Bank N.A.", CountryCode = "US", IsActive = true },
            ["CITIUS33"] = new() { BIC = "CITIUS33", InstitutionName = "Citibank N.A.", CountryCode = "US", IsActive = true },
            ["DEUTDEFF"] = new() { BIC = "DEUTDEFF", InstitutionName = "Deutsche Bank AG", CountryCode = "DE", IsActive = true },
            ["FIRNZAJJ"] = new() { BIC = "FIRNZAJJ", InstitutionName = "First National Bank", CountryCode = "ZA", IsActive = true },
            ["HSBCHKHH"] = new() { BIC = "HSBCHKHH", InstitutionName = "HSBC Hong Kong", CountryCode = "HK", IsActive = true },
            ["HSBCGB22"] = new() { BIC = "HSBCGB22", InstitutionName = "HSBC Bank plc", CountryCode = "GB", IsActive = true },
            ["INGBNL2A"] = new() { BIC = "INGBNL2A", InstitutionName = "ING Bank N.V.", CountryCode = "NL", IsActive = true },
            ["IRVTUS3N"] = new() { BIC = "IRVTUS3N", InstitutionName = "The Bank of New York Mellon", CountryCode = "US", IsActive = true },
            ["IVESZAJJ"] = new() { BIC = "IVESZAJJ", InstitutionName = "Investec Bank Limited", CountryCode = "ZA", IsActive = true },
            ["MIDLGB22"] = new() { BIC = "MIDLGB22", InstitutionName = "HSBC Bank plc", CountryCode = "GB", IsActive = true },
            ["SBZAZAJJ"] = new() { BIC = "SBZAZAJJ", InstitutionName = "Standard Bank of South Africa", CountryCode = "ZA", IsActive = true },
        };

        public ISO20022DataEnrichmentService(
            ILogger<ISO20022DataEnrichmentService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("SWIFTRef");
            _cache = cache;
        }

        public async Task<EnrichmentResult> EnrichPaymentDataAsync(ISO20022PaymentRequest request)
        {
            var result = new EnrichmentResult
            {
                Success = true,
                EnrichedFields = new Dictionary<string, string>()
            };

            try
            {
                if (!string.IsNullOrWhiteSpace(request.Debtor.BIC))
                {
                    var debtorBicDetails = await GetBICDetailsAsync(request.Debtor.BIC);
                    if (debtorBicDetails != null)
                    {
                        if (string.IsNullOrWhiteSpace(request.Debtor.Name))
                        {
                            request.Debtor.Name = debtorBicDetails.InstitutionName;
                            result.EnrichedFields["Debtor.Name"] = debtorBicDetails.InstitutionName;
                        }

                        if (string.IsNullOrWhiteSpace(request.Debtor.Country))
                        {
                            request.Debtor.Country = debtorBicDetails.CountryCode;
                            result.EnrichedFields["Debtor.Country"] = debtorBicDetails.CountryCode;
                        }

                        if (string.IsNullOrWhiteSpace(request.Debtor.AddressLine1) && !string.IsNullOrWhiteSpace(debtorBicDetails.Address))
                        {
                            request.Debtor.AddressLine1 = debtorBicDetails.Address;
                            result.EnrichedFields["Debtor.AddressLine1"] = debtorBicDetails.Address;
                        }
                    }
                }

                if (!string.IsNullOrWhiteSpace(request.Creditor.BIC))
                {
                    var creditorBicDetails = await GetBICDetailsAsync(request.Creditor.BIC);
                    if (creditorBicDetails != null)
                    {
                        if (string.IsNullOrWhiteSpace(request.Creditor.Country))
                        {
                            request.Creditor.Country = creditorBicDetails.CountryCode;
                            result.EnrichedFields["Creditor.Country"] = creditorBicDetails.CountryCode;
                        }

                        if (string.IsNullOrWhiteSpace(request.Creditor.AddressLine1) && !string.IsNullOrWhiteSpace(creditorBicDetails.Address))
                        {
                            request.Creditor.AddressLine1 = creditorBicDetails.Address;
                            result.EnrichedFields["Creditor.AddressLine1"] = creditorBicDetails.Address;
                        }

                        result.EnrichedFields["Creditor.BankName"] = creditorBicDetails.InstitutionName;
                    }
                }

                if (!string.IsNullOrWhiteSpace(request.Debtor.Country))
                {
                    var countryDetails = await GetCountryDetailsAsync(request.Debtor.Country);
                    if (countryDetails != null)
                    {
                        result.EnrichedFields["Debtor.CountryName"] = countryDetails.CountryName;
                    }
                }

                if (!string.IsNullOrWhiteSpace(request.Creditor.Country))
                {
                    var countryDetails = await GetCountryDetailsAsync(request.Creditor.Country);
                    if (countryDetails != null)
                    {
                        result.EnrichedFields["Creditor.CountryName"] = countryDetails.CountryName;
                    }
                }

                var currencyDetails = await GetCurrencyDetailsAsync(request.Currency);
                if (currencyDetails != null)
                {
                    result.EnrichedFields["Currency.Name"] = currencyDetails.CurrencyName;
                    result.EnrichedFields["Currency.NumericCode"] = currencyDetails.NumericCode;
                    result.EnrichedFields["Currency.MinorUnits"] = currencyDetails.MinorUnits.ToString();
                }

                await _auditTrail.LogAsync("ISO20022DataEnrichmentCompleted", new
                {
                    endToEndId = request.EndToEndId,
                    enrichedFieldCount = result.EnrichedFields.Count,
                    enrichedFields = result.EnrichedFields.Keys.ToList()
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enriching ISO20022 payment data");
                throw;
            }
        }

        public async Task<BICDetails?> GetBICDetailsAsync(string bic)
        {
            if (string.IsNullOrWhiteSpace(bic))
                return null;

            var bicKey = bic.ToUpperInvariant();
            var cacheKey = $"bic:{bicKey}";

            var cachedJson = await _cache.GetStringAsync(cacheKey);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<BICDetails>(cachedJson, _jsonOpts);

            try
            {
                var details = await GetBICDetailsFromSwiftRefAsync(bicKey);
                if (details == null)
                    details = GetInternalBicDetails(bicKey);
                if (details != null)
                    await _cache.SetStringAsync(cacheKey, JsonSerializer.Serialize(details), BicCacheTtl);
                return details;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to retrieve BIC details for {BIC}", bic);
                return GetInternalBicDetails(bicKey);
            }
        }

        private BICDetails? GetInternalBicDetails(string bic)
        {
            var useInternal = _configuration.GetValue<bool>("ISO20022:DataEnrichment:UseInternalReferenceData", true);
            if (!useInternal)
                return null;

            if (InternalBicDirectory.TryGetValue(bic, out var exact))
                return exact;

            var bic8 = bic.Length >= 8 ? bic[..8] : bic;
            return InternalBicDirectory.TryGetValue(bic8, out var prefix) ? prefix : null;
        }

        private async Task<BICDetails?> GetBICDetailsFromSwiftRefAsync(string bic)
        {
            var useSWIFTRef = _configuration.GetValue<bool>("ISO20022:DataEnrichment:UseSWIFTRef")
                || _configuration.GetValue<bool>("ISO20022:UseSWIFTRef");
            var apiKey = _configuration["ISO20022:DataEnrichment:SWIFTRefApiKey"]
                ?? _configuration["ISO20022:SWIFTRefApiKey"];
            var apiUrl = _configuration["ISO20022:DataEnrichment:SWIFTRefApiUrl"]
                ?? _configuration["ISO20022:SWIFTRefApiUrl"]
                ?? "https://swiftref.swift.com/api/v1";

            if (!useSWIFTRef || string.IsNullOrWhiteSpace(apiKey))
            {
                _logger.LogDebug("SWIFTRef not configured — using internal BIC reference for {BIC}", bic);
                return null;
            }

            var request = new HttpRequestMessage(HttpMethod.Get, $"{apiUrl}/bics/{bic}");
            request.Headers.Add("X-API-Key", apiKey);
            request.Headers.Add("Accept", "application/json");
            var response = await _httpClient.SendAsync(request);
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("SWIFTRef API returned {StatusCode} for BIC {BIC}", response.StatusCode, bic);
                return null;
            }
            var content = await response.Content.ReadAsStringAsync();
            return JsonSerializer.Deserialize<BICDetails>(content, _jsonOpts);
        }

        public async Task<CountryDetails?> GetCountryDetailsAsync(string countryCode)
        {
            if (string.IsNullOrWhiteSpace(countryCode))
                return null;

            var key = countryCode.ToUpperInvariant();
            if (!CountryNames.TryGetValue(key, out var name))
                return null;

            return await Task.FromResult(new CountryDetails { CountryCode = key, CountryName = name });
        }

        public async Task<CurrencyDetails?> GetCurrencyDetailsAsync(string currencyCode)
        {
            if (string.IsNullOrWhiteSpace(currencyCode))
                return null;

            var key = currencyCode.ToUpperInvariant();
            if (!CurrencyData.TryGetValue(key, out var info))
                return await Task.FromResult<CurrencyDetails?>(null);

            return await Task.FromResult(new CurrencyDetails
            {
                CurrencyCode = key,
                CurrencyName = info.name,
                NumericCode = info.numericCode,
                MinorUnits = info.minorUnits
            });
        }
    }

    public class EnrichmentResult
    {
        public bool Success { get; set; }
        public Dictionary<string, string> EnrichedFields { get; set; } = new();
        public string? Error { get; set; }
    }

    public class BICDetails
    {
        public string BIC { get; set; } = string.Empty;
        public string InstitutionName { get; set; } = string.Empty;
        public string CountryCode { get; set; } = string.Empty;
        public string? Address { get; set; }
        public bool IsActive { get; set; }
    }

    public class CountryDetails
    {
        public string CountryCode { get; set; } = string.Empty;
        public string CountryName { get; set; } = string.Empty;
    }

    public class CurrencyDetails
    {
        public string CurrencyCode { get; set; } = string.Empty;
        public string CurrencyName { get; set; } = string.Empty;
        public string NumericCode { get; set; } = string.Empty;
        public int MinorUnits { get; set; }
    }
}
