using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using FabricKoreIdService = Common.Fabric.Services.IKoreIdService;
using System.Security.Cryptography;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public class KoreIdServiceAdapter : IKoreIdService
    {
        private readonly ILogger<KoreIdServiceAdapter> _logger;
        private readonly FabricKoreIdService _koreIdService;

        public KoreIdServiceAdapter(
            ILogger<KoreIdServiceAdapter> logger,
            FabricKoreIdService koreIdService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
        }

        public Task<string> GenerateKoreIdAsync(string prefix, CancellationToken ct = default)
        {
            try
            {
                string koreId;
                
                switch (prefix.ToUpperInvariant())
                {
                    case "TXN":
                    case "TRANSACTION":
                        koreId = _koreIdService.GenerateTransactionKoreId();
                        break;
                    case "VLT":
                    case "VAULT":
                        koreId = _koreIdService.GenerateVaultKoreId();
                        break;
                    case "ENT":
                    case "ENTITY":
                        koreId = _koreIdService.GenerateEntityKoreId();
                        break;
                    case "STL":
                    case "SETTLEMENT":
                        koreId = _koreIdService.GenerateSettlementKoreId();
                        break;
                    case "BRD":
                    case "BROADCAST":
                        koreId = _koreIdService.GenerateBroadcastKoreId();
                        break;
                    case "SYN":
                    case "SYNC":
                        koreId = _koreIdService.GenerateSyncKoreId();
                        break;
                    default:
                        koreId = _koreIdService.GenerateKoreIdWithCustomPrefix(prefix);
                        break;
                }
                
                _logger.LogDebug("Generated KoreId: {KoreId} with prefix {Prefix}", koreId, prefix);
                return Task.FromResult(koreId); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate KoreId with prefix {Prefix}", prefix);
                var fallbackId = $"KORE-{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper()}";
                return Task.FromResult(fallbackId); // Production: sync result wrapped
            }
        }

        public async Task<bool> ValidateKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            try
            {
                var result = await _koreIdService.ValidateKoreIdAsync(koreId, ct);
                return result.IsValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to validate KoreId {KoreId}", koreId);
                return _koreIdService.ValidateKoreId(koreId);
            }
        }
    }
}
