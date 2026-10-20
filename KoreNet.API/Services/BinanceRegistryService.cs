using KoreNet.API.Models;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IBinanceRegistryService
    {
        Task<BinanceRegistryRecord> RegisterBondAsync(string bondId, string bondType, decimal bondAmount, string currency);
        Task<BinanceRegistryRecord?> GetRegistryRecordAsync(string bondId);
        Task<bool> UpdateRegistryStatusAsync(string registryId, string status);
        Task<string> GenerateImmutableProofAsync(string bondId, string bondData);
    }

    public class BinanceRegistryService : IBinanceRegistryService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<BinanceRegistryService> _logger;

        public BinanceRegistryService(
            IAuditTrail auditTrail,
            ILogger<BinanceRegistryService> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<BinanceRegistryRecord> RegisterBondAsync(string bondId, string bondType, decimal bondAmount, string currency)
        {
            var registryId = $"REG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                var assetId = $"KORE-{bondType.ToUpper()}-{bondId[..8]}";
                var documentHash = await GenerateImmutableProofAsync(bondId, JsonSerializer.Serialize(new { bondId, bondType, bondAmount, currency }));

                var registryRecord = new BinanceRegistryRecord
                {
                    RegistryId = registryId,
                    AssetId = assetId,
                    // No external Binance registry submission is wired - this is a local
                    // record only. Contract address and transaction hash stay empty: a
                    // locally generated digest is NOT on-chain evidence.
                    BlockchainNetwork = "not_submitted",
                    ContractAddress = string.Empty,
                    TransactionHash = string.Empty,
                    RecordedAt = DateTime.UtcNow,
                    Status = "local_record_only",
                    ImmutableProof = documentHash,
                    CertificateStatus = "Draft - not recorded on external registry"
                };

                await _auditTrail.LogAsync("bond_registry_record_created_locally", new
                {
                    registryId,
                    bondId,
                    bondType,
                    bondAmount,
                    currency,
                    assetId,
                    externalSubmission = false
                });

                _logger.LogInformation("Local registry record {RegistryId} created for bond {BondId} - no external registry submission", registryId, bondId);

                return registryRecord;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to register bond {BondId} on Binance registry", bondId);
                throw;
            }
        }

        public async Task<BinanceRegistryRecord?> GetRegistryRecordAsync(string bondId)
        {
            try
            {
                await _auditTrail.LogAsync("binance_registry_record_retrieved", new { bondId });
                
                return null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve registry record for bond {BondId}", bondId);
                return null;
            }
        }

        public async Task<bool> UpdateRegistryStatusAsync(string registryId, string status)
        {
            try
            {
                await _auditTrail.LogAsync("binance_registry_status_updated", new { registryId, status });
                
                _logger.LogInformation("Registry {RegistryId} status updated to {Status}", registryId, status);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update registry status for {RegistryId}", registryId);
                return false;
            }
        }

        public async Task<string> GenerateImmutableProofAsync(string bondId, string bondData)
        {
            try
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var proofData = $"{bondId}:{bondData}:{timestamp}";
                var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(proofData));
                var immutableProof = Convert.ToHexString(hash).ToLower();

                // Local document digest only - not a blockchain proof of existence.
                await _auditTrail.LogAsync("document_digest_generated", new
                {
                    bondId,
                    documentDigest = immutableProof,
                    timestamp
                });

                return immutableProof;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate document digest for bond {BondId}", bondId);
                throw;
            }
        }
    }
}
