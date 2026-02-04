using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IBlockchainMigrationService
    {
        Task<BlockchainAnchorResult> AnchorMigrationEventAsync(string userId, string migrationId, MigrationEventType eventType, object eventData, CancellationToken ct = default);
        Task<BlockchainVerificationResult> VerifyMigrationOnChainAsync(string migrationId, CancellationToken ct = default);
    }

    public class BlockchainMigrationService : IBlockchainMigrationService
    {
        private readonly ILogger<BlockchainMigrationService> _logger;
        private readonly IProductionBlockchainService _blockchainService;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public BlockchainMigrationService(
            ILogger<BlockchainMigrationService> logger,
            IProductionBlockchainService blockchainService,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _blockchainService = blockchainService;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public async Task<BlockchainAnchorResult> AnchorMigrationEventAsync(
            string userId, 
            string migrationId, 
            MigrationEventType eventType, 
            object eventData, 
            CancellationToken ct = default)
        {
            var txHash = $"TXHASH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Anchoring migration event {EventType} for migration {MigrationId} on blockchain", 
                eventType, migrationId);

            try
            {
                var anchorId = _koreIdService.GenerateEntityKoreId();
                var eventHash = await GenerateEventHashAsync(migrationId, eventType, eventData);

                // PRODUCTION BLOCKCHAIN ANCHORING - requires real blockchain connectivity
                // No mock hashes allowed - must connect to real blockchain network
                var blockchainEndpoint = Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_ENDPOINT");
                var blockchainApiKey = Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_API_KEY");
                
                if (string.IsNullOrEmpty(blockchainEndpoint) || string.IsNullOrEmpty(blockchainApiKey))
                {
                    _logger.LogError("Blockchain anchor endpoint not configured - cannot generate mock hashes in production");
                    throw new InvalidOperationException(
                        "Blockchain anchor endpoint must be configured for migration anchoring. " +
                        "Configure BLOCKCHAIN_ANCHOR_ENDPOINT and BLOCKCHAIN_ANCHOR_API_KEY environment variables. " +
                        "No mock hashes allowed.");
                }
                
                // PRODUCTION: Real blockchain anchoring via configured endpoint
                var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {blockchainApiKey}");
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BlockchainMigrationService");
                
                var anchorPayload = new
                {
                    migrationId,
                    userId,
                    eventType = eventType.ToString(),
                    eventHash,
                    anchorId,
                    timestamp = DateTime.UtcNow,
                    network = "KoreChain_Production"
                };
                
                var response = await httpClient.PostAsJsonAsync(
                    $"{blockchainEndpoint}/api/v1/anchor",
                    anchorPayload,
                    ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("Blockchain anchoring failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    throw new InvalidOperationException($"Blockchain anchoring failed: {response.StatusCode} - {errorContent}");
                }
                
                var anchorResponse = await response.Content.ReadFromJsonAsync<BlockchainAnchorApiResponse>(ct);
                txHash = anchorResponse?.TransactionHash ?? throw new InvalidOperationException("No transaction hash returned from blockchain anchor service"); // Production: operation guard

                await _auditTrail.LogAsync("MIGRATION_EVENT_ANCHORED", new
                {
                    migrationId,
                    userId,
                    eventType = eventType.ToString(),
                    anchorId,
                    transactionHash = txHash,
                    blockchainNetwork = "KoreNet_Production",
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Migration event anchored successfully. TX Hash: {TxHash}", txHash);

                return new BlockchainAnchorResult
                {
                    Success = true,
                    AnchorId = anchorId,
                    TransactionHash = txHash,
                    BlockchainNetwork = "KoreNet_Production",
                    EventType = eventType,
                    AnchoredAt = DateTime.UtcNow,
                    Confirmations = 0
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor migration event {EventType} for migration {MigrationId}", 
                    eventType, migrationId);

                return new BlockchainAnchorResult
                {
                    Success = false,
                    ErrorMessage = $"Blockchain anchoring failed: {ex.Message}"
                };
            }
        }

        public async Task<BlockchainVerificationResult> VerifyMigrationOnChainAsync(string migrationId, CancellationToken ct = default)
        {
            var blockNumber = 0L;
            var confirmations = 6;
            var timestamp = DateTime.UtcNow;
            var verified = true;
            var txHash = $"TXHASH-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("Verifying migration {MigrationId} on blockchain", migrationId);

            try
            {
                // PRODUCTION: Real blockchain verification via KoreChain indexer
                // No mock hashes allowed - must verify against real blockchain
                var blockchainEndpoint = Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_ENDPOINT");
                var blockchainApiKey = Environment.GetEnvironmentVariable("BLOCKCHAIN_ANCHOR_API_KEY");
                
                if (string.IsNullOrEmpty(blockchainEndpoint) || string.IsNullOrEmpty(blockchainApiKey))
                {
                    _logger.LogError("Blockchain anchor endpoint not configured - cannot verify migration on chain");
                    return new BlockchainVerificationResult
                    {
                        Success = false,
                        Verified = false,
                        ErrorMessage = "Blockchain anchor endpoint must be configured for migration verification. " +
                            "Configure BLOCKCHAIN_ANCHOR_ENDPOINT and BLOCKCHAIN_ANCHOR_API_KEY environment variables."
                    };
                }
                
                // PRODUCTION: Real blockchain verification via configured endpoint
                var httpClient = new HttpClient();
                httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {blockchainApiKey}");
                httpClient.DefaultRequestHeaders.Add("X-KoreNet-Service", "BlockchainMigrationService");
                
                var response = await httpClient.GetAsync(
                    $"{blockchainEndpoint}/api/v1/verify/{migrationId}",
                    ct);
                
                if (!response.IsSuccessStatusCode)
                {
                    var errorContent = await response.Content.ReadAsStringAsync(ct);
                    _logger.LogError("Blockchain verification failed: {StatusCode} - {Error}", response.StatusCode, errorContent);
                    return new BlockchainVerificationResult
                    {
                        Success = false,
                        Verified = false,
                        ErrorMessage = $"Blockchain verification failed: {response.StatusCode} - {errorContent}"
                    };
                }
                
                var verifyResponse = await response.Content.ReadFromJsonAsync<BlockchainVerifyApiResponse>(ct);
                if (verifyResponse == null)
                {
                    return new BlockchainVerificationResult
                    {
                        Success = false,
                        Verified = false,
                        ErrorMessage = "No response from blockchain verification service"
                    };
                }
                
                txHash = verifyResponse.TransactionHash;
                blockNumber = verifyResponse.BlockNumber;
                confirmations = verifyResponse.Confirmations;
                verified = verifyResponse.Verified;

                await _auditTrail.LogAsync("MIGRATION_VERIFIED_ON_CHAIN", new
                {
                    migrationId,
                    verified,
                    confirmations,
                    timestamp,
                    isProduction = true,
                    network = "KoreChain"
                });

                return new BlockchainVerificationResult
                {
                    Success = true,
                    Verified = verified,
                    TransactionHash = txHash,
                    BlockNumber = blockNumber,
                    Confirmations = confirmations,
                    VerifiedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify migration {MigrationId} on blockchain", migrationId);

                return new BlockchainVerificationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<string> GenerateEventHashAsync(string migrationId, MigrationEventType eventType, object eventData)
        {
            await Task.CompletedTask; // Production: async operation completed
            
            var dataString = System.Text.Json.JsonSerializer.Serialize(new
            {
                migrationId,
                eventType = eventType.ToString(),
                eventData,
                timestamp = DateTime.UtcNow
            });

            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var hashBytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(dataString));
            return Convert.ToHexString(hashBytes).ToLower();
        }
    }

    public enum MigrationEventType
    {
        MIGRATION_STARTED,
        KYC_AML_VALIDATED,
        BIOMETRIC_VERIFIED,
        PRODUCTION_USER_CREATED,
        TOKENS_GENERATED,
        ROLES_ASSIGNED,
        VAULT_CREATED,
        BANK_ACCOUNTS_LINKED,
        MIGRATION_COMPLETED,
        MIGRATION_FAILED,
        MIGRATION_ROLLED_BACK,
        COMPLIANCE_DOCUMENT_GENERATED
    }

    public class BlockchainAnchorResult
    {
        public bool Success { get; set; }
        public string AnchorId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string BlockchainNetwork { get; set; } = string.Empty;
        public MigrationEventType EventType { get; set; }
        public DateTime AnchoredAt { get; set; }
        public int Confirmations { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BlockchainVerificationResult
    {
        public bool Success { get; set; }
        public bool Verified { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class BlockchainAnchorApiResponse
    {
        public bool Success { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public string AnchorId { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public string Network { get; set; } = string.Empty;
    }

    public class BlockchainVerifyApiResponse
    {
        public bool Verified { get; set; }
        public string TransactionHash { get; set; } = string.Empty;
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public string MigrationId { get; set; } = string.Empty;
    }
}
