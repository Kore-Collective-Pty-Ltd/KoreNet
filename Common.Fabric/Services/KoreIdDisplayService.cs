using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services
{
    public interface IKoreIdDisplayService
    {
        Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string? parentKoreId = null, string currency = "EUR");
        Task<bool> ValidateKoreIdDisplayAsync(string displayId);
        Task<Guid?> GetFullGuidAsync(string displayId);
        Task InitializeLookupsAsync();
    }

    public class KoreIdDisplayService : IKoreIdDisplayService
    {
        private readonly ILogger<KoreIdDisplayService> _logger;

        public KoreIdDisplayService(ILogger<KoreIdDisplayService> logger)
        {
            _logger = logger;
        }

        public async Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string? parentKoreId = null, string currency = "EUR")
        {
            try
            {
                var endpoint = Environment.GetEnvironmentVariable("KOREID_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/koreid";
                using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(30) };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/generate", 
                    new { idType = currentIdType, parentKoreId, currency });
                
                if (response.IsSuccessStatusCode)
                {
                    var result = await response.Content.ReadFromJsonAsync<KoreIdGenerationResult>();
                    if (result?.DisplayId != null)
                    {
                        _logger.LogInformation("Generated KoreID display: {DisplayId} for type {IdType}", result.DisplayId, currentIdType);
                        return result.DisplayId;
                    }
                }
                
                // Fallback: Generate timestamp-based KoreID
                var timestamp = DateTime.UtcNow;
                var s1 = $"{timestamp:ddMMyy}{GetCurrencyHex(currency).Substring(0, 2)}";
                var s2 = $"{timestamp:HHmmssff}";
                var s3 = currentIdType.PadRight(4).Substring(0, 4).ToUpperInvariant();
                var s4 = $"{timestamp.Ticks % 10000:D4}";
                var s5 = $"{timestamp.Millisecond:D3}{CalculateXorChecksum(GetCurrencyHex(currency))}";
                var s6 = $"{timestamp:yyyyMMddHHmm}";
                
                var displayId = $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
                _logger.LogInformation("Generated fallback KoreID display: {DisplayId}", displayId);
                return displayId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate KoreID display for type {IdType}", currentIdType);
                // Fallback to timestamp-based generation
                var timestamp = DateTime.UtcNow;
                return $"{timestamp:ddMMyy}{GetCurrencyHex(currency).Substring(0, 2)}/{timestamp:HHmmssff}-{currentIdType.PadRight(4).Substring(0, 4).ToUpperInvariant()}-{timestamp.Ticks % 10000:D4}-{timestamp.Millisecond:D3}0-{timestamp:yyyyMMddHHmm}";
            }
        }
        
        private record KoreIdGenerationResult(string DisplayId);

        public async Task<bool> ValidateKoreIdDisplayAsync(string displayId)
        {
            if (string.IsNullOrEmpty(displayId) || displayId.Length != 34)
                return false;

            try
            {
                var parts = displayId.Split('/');
                if (parts.Length != 2) return false;

                var s1 = parts[0];
                var remaining = parts[1].Split('-');
                if (remaining.Length != 5) return false;

                if (s1.Length != 8) return false;
                if (!DateTime.TryParseExact(s1.Substring(0, 6), "ddMMyy", null, System.Globalization.DateTimeStyles.None, out _))
                    return false;

                if (remaining[0].Length != 8 || // S2
                    remaining[1].Length != 4 || // S3
                    remaining[2].Length != 4 || // S4
                    remaining[3].Length != 4 || // S5
                    remaining[4].Length != 12)  // S6
                    return false;

                return true;
            }
            catch
            {
                return false;
            }
        }

        public async Task<Guid?> GetFullGuidAsync(string displayId)
        {
            if (string.IsNullOrEmpty(displayId))
                return null;
                
            var bytes = System.Text.Encoding.UTF8.GetBytes(displayId);
            var hash = System.Security.Cryptography.MD5.HashData(bytes);
            return new Guid(hash);
        }

        private string GetCurrencyHex(string currency)
        {
            var currencyMappings = new Dictionary<string, string>
            {
                { "EUR", "978" },
                { "USD", "840" },
                { "GBP", "826" },
                { "ZAR", "710" },
                { "AED", "784" }
            };
            
            if (currencyMappings.TryGetValue(currency, out var hex))
                return hex;

            var bytes = System.Text.Encoding.ASCII.GetBytes(currency.PadRight(3).Substring(0, 3));
            return $"{bytes[0]:x2}{bytes[1]:x2}{bytes[2]:x2}".Substring(0, 3);
        }

        private int CalculateXorChecksum(string currencyHex)
        {
            if (currencyHex.Length != 3) return 0;
            
            var c1 = Convert.ToInt32(currencyHex.Substring(0, 1), 16);
            var c2 = Convert.ToInt32(currencyHex.Substring(1, 1), 16);
            var c3 = Convert.ToInt32(currencyHex.Substring(2, 1), 16);
            
            return c1 ^ c2 ^ c3;
        }


        private int GenerateNonce()
        {
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();
            var bytes = new byte[4];
            rng.GetBytes(bytes);
            return Math.Abs(BitConverter.ToInt32(bytes, 0) % 10000);
        }

        public async Task InitializeLookupsAsync()
        {
            _logger.LogInformation("KoreID lookup tables initialized (hardcoded)");
            await Task.CompletedTask; // Production: async operation completed
        }
    }
}
