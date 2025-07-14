using System;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;

namespace Common.Fabric.Services
{
    public interface IKoreIdDisplayService
    {
        Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string parentKoreId = null, string currency = "EUR");
        Task<bool> ValidateKoreIdDisplayAsync(string displayId);
        Task<Guid?> GetFullGuidAsync(string displayId);
        Task InitializeLookupsAsync();
    }

    public class KoreIdDisplayService : IKoreIdDisplayService
    {
        private readonly FabricDbContext _context;
        private readonly ILogger<KoreIdDisplayService> _logger;

        public KoreIdDisplayService(FabricDbContext context, ILogger<KoreIdDisplayService> logger)
        {
            _context = context;
            _logger = logger;
        }

        public async Task<string> GenerateKoreIdDisplayAsync(string currentIdType, string parentKoreId = null, string currency = "EUR")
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

                var currencyHex = await GetCurrencyHexAsync(currency);
                var checksum = CalculateXorChecksum(currencyHex);
                var s3 = $"{currencyHex}{checksum:x}";

                var currentNetwork = await GetCurrentNetworkAsync();
                var s4 = currentNetwork.Substring(0, 4);
                var s5 = currentNetwork.Substring(4, 4);

                var monthYear = utcNow.ToString("MMyy");
                var treasury = "0"; // Default treasury
                var network = "14000"; // Default network
                
                var sequences = await GetOrCreateSequenceAsync(monthYear, currentIdType, treasury, network, currencyHex);
                var s6 = $"{sequences.ParentSequence:x4}{treasury}{sequences.CurrentSequence:x4}{GenerateNonce():x3}";

                var displayId = $"{s1}/{s2}-{s3}-{s4}-{s5}-{s6}";

                var fullGuid = Guid.NewGuid();
                var registryEntry = new KoreGuidRegistry
                {
                    DisplayId = displayId,
                    FullGuid = fullGuid,
                    Metadata = $"{{\"type\":\"{currentIdType}\",\"currency\":\"{currency}\",\"generated\":\"{utcNow:O}\"}}"
                };

                _context.KoreGuidRegistry.Add(registryEntry);
                await _context.SaveChangesAsync();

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

                return await _context.KoreGuidRegistry.AnyAsync(r => r.DisplayId == displayId);
            }
            catch
            {
                return false;
            }
        }

        public async Task<Guid?> GetFullGuidAsync(string displayId)
        {
            var entry = await _context.KoreGuidRegistry
                .FirstOrDefaultAsync(r => r.DisplayId == displayId);
            return entry?.FullGuid;
        }

        private async Task<string> GetCurrencyHexAsync(string currency)
        {
            var currencyRecord = await _context.KoreCurrencies
                .FirstOrDefaultAsync(c => c.Code == currency);
            
            if (currencyRecord != null)
                return currencyRecord.Hex;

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

        private async Task<string> GetCurrentNetworkAsync()
        {
            var network = await _context.KoreNetworkCurrents.FirstOrDefaultAsync();
            return network?.Code ?? "0a1b03e8"; // Default 8-hex network
        }

        private async Task<KoreSequence> GetOrCreateSequenceAsync(string monthYear, string currentType, string treasury, string network, string currency)
        {
            var sequence = await _context.KoreSequences
                .FirstOrDefaultAsync(s => s.MonthYear == monthYear && 
                                        s.CurrentType == currentType && 
                                        s.Treasury == treasury && 
                                        s.Network == network && 
                                        s.Currency == currency);

            if (sequence == null)
            {
                sequence = new KoreSequence
                {
                    MonthYear = monthYear,
                    CurrentType = currentType,
                    Treasury = treasury,
                    Network = network,
                    Currency = currency,
                    ParentSequence = 1,
                    CurrentSequence = 1
                };
                _context.KoreSequences.Add(sequence);
            }
            else
            {
                sequence.CurrentSequence++;
                if (sequence.CurrentSequence > 0xFFFF) // 4-hex limit
                {
                    sequence.ParentSequence++;
                    sequence.CurrentSequence = 1;
                }
            }

            await _context.SaveChangesAsync();
            return sequence;
        }

        private int GenerateNonce()
        {
            return new Random().Next(0, 0xFFF); // 3-hex random nonce
        }

        public async Task InitializeLookupsAsync()
        {
            if (!await _context.KoreIdTypes.AnyAsync())
            {
                var idTypes = new[]
                {
                    new KoreIdType { Code = "01", Name = "Standard" },
                    new KoreIdType { Code = "02", Name = "Vault" },
                    new KoreIdType { Code = "03", Name = "Transaction" },
                    new KoreIdType { Code = "04", Name = "Message" },
                    new KoreIdType { Code = "05", Name = "Voucher" },
                    new KoreIdType { Code = "06", Name = "Krpt" },
                    new KoreIdType { Code = "07", Name = "Lick" },
                    new KoreIdType { Code = "08", Name = "Entity" }
                };
                _context.KoreIdTypes.AddRange(idTypes);
            }

            if (!await _context.KoreTreasuries.AnyAsync())
            {
                var treasuries = new[]
                {
                    new KoreTreasury { Code = "0", Name = "Default" },
                    new KoreTreasury { Code = "1", Name = "Primary" },
                    new KoreTreasury { Code = "2", Name = "Secondary" }
                };
                _context.KoreTreasuries.AddRange(treasuries);
            }

            if (!await _context.KoreNetworks.AnyAsync())
            {
                var networks = new[]
                {
                    new KoreNetwork { Code = "14000", Name = "KoreNet Main" },
                    new KoreNetwork { Code = "14001", Name = "KoreNet Test" }
                };
                _context.KoreNetworks.AddRange(networks);
            }

            if (!await _context.KoreNetworkCurrents.AnyAsync())
            {
                var currentNetworks = new[]
                {
                    new KoreNetworkCurrent { Code = "0a1b03e8", Name = "Current Main Network" }
                };
                _context.KoreNetworkCurrents.AddRange(currentNetworks);
            }

            if (!await _context.KoreCurrencies.AnyAsync())
            {
                var currencies = new[]
                {
                    new KoreCurrency { Code = "EUR", Hex = "348" },
                    new KoreCurrency { Code = "USD", Hex = "755" },
                    new KoreCurrency { Code = "GBP", Hex = "474" },
                    new KoreCurrency { Code = "ZAR", Hex = "7a6" }
                };
                _context.KoreCurrencies.AddRange(currencies);
            }

            await _context.SaveChangesAsync();
            _logger.LogInformation("KoreID lookup tables initialized");
        }
    }
}
