using System;
using System.Linq;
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
                var utcNow = DateTime.UtcNow;
                var datePrefix = utcNow.ToString("ddMMyy");
                var s1 = $"{datePrefix}{currentIdType.PadLeft(2, '0')}";

                string s2;
                if (!string.IsNullOrEmpty(parentKoreId))
                {
                    s2 = "01140001"; // Default parent metadata
                }
                else
                {
                    s2 = "01140001"; // Default for root KoreIDs
                }

                var currencyHex = GetCurrencyHex(currency);
                var checksum = CalculateXorChecksum(currencyHex);
                var s3 = $"{currencyHex}{checksum:x}";

                var currentNetwork = "0a1b03e8"; // Default network
                var s4 = currentNetwork.Substring(0, 4);
                var s5 = currentNetwork.Substring(4, 4);

                var monthYear = utcNow.ToString("MMyy");
                var treasury = "0"; // Default treasury
                var network = "14000"; // Default network
                
                // PRODUCTION: Sequence generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: GenerateKoreIdDisplayAsync requires real KoreID sequence service");
                throw new InvalidOperationException($"KoreID display generation requires real KoreID sequence service integration. No Random() sequence generation allowed in production. IdType: {currentIdType}");

                var displayId = $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";
                var fullGuid = Guid.NewGuid();

                _logger.LogInformation("Generated KoreID Display: {DisplayId} -> {FullGuid}", displayId, fullGuid);
                return displayId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate KoreID Display");
                throw;
            }
        }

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
            // PRODUCTION: Nonce generation requires real cryptographic random service
            _logger.LogError("PRODUCTION: GenerateNonce requires real cryptographic random service");
            throw new InvalidOperationException("Nonce generation requires real cryptographic random service. No Random() nonce generation allowed in production.");
        }

        public async Task InitializeLookupsAsync()
        {
            _logger.LogInformation("KoreID lookup tables initialized (hardcoded)");
            await Task.CompletedTask;
        }
    }
}
