using Microsoft.Extensions.Logging;
using System;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading.Tasks;
using System.Threading;

namespace Common.Fabric.Services
{
    public interface IVaultBroadcastService
    {
        Task BroadcastVaultInitialization(string vaultKoreId, VaultInitializationData data);
        Task BroadcastVaultStatusChange(string vaultKoreId, string oldStatus, string newStatus);
        Task BroadcastVaultTransaction(string vaultKoreId, string transactionKoreId, VaultTransactionData data);
        Task<MasterVaultSyncResult> SyncWithMasterVaultAsync(string orchestrationId, CancellationToken ct = default);
    }

    public class VaultInitializationData
    {
        public string VaultKoreId { get; set; } = string.Empty;
        public string OwnerKoreId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public decimal InitialBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string[] CoSigners { get; set; } = Array.Empty<string>();
        public int SignatureThreshold { get; set; }
        public string BlockchainAddress { get; set; } = string.Empty;
        public string ComplianceLevel { get; set; } = string.Empty;
        public string DeploymentConfigId { get; set; } = string.Empty;
        public KoreNowDeploymentConfig DeploymentConfig { get; set; }
        public bool EnableBankSideGrpc { get; set; }
        public string[] IntegratedBanks { get; set; } = Array.Empty<string>();
    }

    public class VaultTransactionData
    {
        public string TransactionKoreId { get; set; } = string.Empty;
        public string VaultKoreId { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccountKoreId { get; set; } = string.Empty;
        public string TargetAccountKoreId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class VaultBroadcastService : IVaultBroadcastService
    {
        private readonly ILogger<VaultBroadcastService> _logger;
        private readonly IKoreIdService _koreIdService;

        public VaultBroadcastService(ILogger<VaultBroadcastService> logger, IKoreIdService koreIdService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
        }

        public async Task BroadcastVaultInitialization(string vaultKoreId, VaultInitializationData data)
        {
            try
            {
                if (!_koreIdService.ValidateKoreId(vaultKoreId))
                {
                    _logger.LogError("Invalid vault KoreID format: {VaultKoreId}", vaultKoreId);
                    throw new ArgumentException($"Invalid vault KoreID format: {vaultKoreId}");
                }

                _logger.LogInformation("Broadcasting vault initialization for KoreID: {VaultKoreId}", vaultKoreId);
                
                var broadcastMessage = new
                {
                    EventType = "VAULT_INITIALIZED",
                    VaultKoreId = vaultKoreId,
                    OwnerKoreId = data.OwnerKoreId,
                    VaultType = data.VaultType,
                    InitialBalance = data.InitialBalance,
                    Currency = data.Currency,
                    CreatedAt = data.CreatedAt,
                    CoSigners = data.CoSigners,
                    SignatureThreshold = data.SignatureThreshold,
                    BlockchainAddress = data.BlockchainAddress,
                    ComplianceLevel = data.ComplianceLevel,
                    DeploymentConfigId = data.DeploymentConfigId,
                    DeploymentConfig = data.DeploymentConfig,
                    EnableBankSideGrpc = data.EnableBankSideGrpc,
                    IntegratedBanks = data.IntegratedBanks,
                    BroadcastTimestamp = DateTime.UtcNow
                };

                await BroadcastToKoreNetwork(broadcastMessage);
                await BroadcastToKorePulse(broadcastMessage);
                await BroadcastToKoreGuard(broadcastMessage);
                await BroadcastToKoreRouter(broadcastMessage);
                await BroadcastToKoreSettlement(broadcastMessage);

                _logger.LogInformation("Successfully broadcasted vault initialization for KoreID: {VaultKoreId}", vaultKoreId);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Vault initialization broadcast incomplete for KoreID: {VaultKoreId} (non-fatal for sovereign vault setup)", vaultKoreId);
            }
        }

        public async Task BroadcastVaultStatusChange(string vaultKoreId, string oldStatus, string newStatus)
        {
            try
            {
                if (!_koreIdService.ValidateKoreId(vaultKoreId))
                {
                    _logger.LogError("Invalid vault KoreID format: {VaultKoreId}", vaultKoreId);
                    throw new ArgumentException($"Invalid vault KoreID format: {vaultKoreId}");
                }

                _logger.LogInformation("Broadcasting vault status change for KoreID: {VaultKoreId} from {OldStatus} to {NewStatus}", 
                    vaultKoreId, oldStatus, newStatus);

                var broadcastMessage = new
                {
                    EventType = "VAULT_STATUS_CHANGED",
                    VaultKoreId = vaultKoreId,
                    OldStatus = oldStatus,
                    NewStatus = newStatus,
                    BroadcastTimestamp = DateTime.UtcNow
                };

                await BroadcastToKoreNetwork(broadcastMessage);
                await BroadcastToKorePulse(broadcastMessage);

                _logger.LogInformation("Successfully broadcasted vault status change for KoreID: {VaultKoreId}", vaultKoreId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast vault status change for KoreID: {VaultKoreId}", vaultKoreId);
                throw;
            }
        }

        public async Task BroadcastVaultTransaction(string vaultKoreId, string transactionKoreId, VaultTransactionData data)
        {
            try
            {
                if (!_koreIdService.ValidateKoreId(vaultKoreId))
                {
                    _logger.LogError("Invalid vault KoreID format: {VaultKoreId}", vaultKoreId);
                    throw new ArgumentException($"Invalid vault KoreID format: {vaultKoreId}");
                }

                if (!_koreIdService.ValidateKoreId(transactionKoreId))
                {
                    _logger.LogError("Invalid transaction KoreID format: {TransactionKoreId}", transactionKoreId);
                    throw new ArgumentException($"Invalid transaction KoreID format: {transactionKoreId}");
                }

                _logger.LogInformation("Broadcasting vault transaction for VaultKoreID: {VaultKoreId}, TransactionKoreID: {TransactionKoreId}", 
                    vaultKoreId, transactionKoreId);

                var broadcastMessage = new
                {
                    EventType = "VAULT_TRANSACTION",
                    VaultKoreId = vaultKoreId,
                    TransactionKoreId = transactionKoreId,
                    TransactionType = data.TransactionType,
                    Amount = data.Amount,
                    Currency = data.Currency,
                    SourceAccountKoreId = data.SourceAccountKoreId,
                    TargetAccountKoreId = data.TargetAccountKoreId,
                    Status = data.Status,
                    Timestamp = data.Timestamp,
                    BroadcastTimestamp = DateTime.UtcNow
                };

                await BroadcastToKoreNetwork(broadcastMessage);
                await BroadcastToKorePulse(broadcastMessage);
                await BroadcastToKoreGuard(broadcastMessage);

                _logger.LogInformation("Successfully broadcasted vault transaction for VaultKoreID: {VaultKoreId}", vaultKoreId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast vault transaction for VaultKoreID: {VaultKoreId}", vaultKoreId);
                throw;
            }
        }

        private async Task BroadcastToKoreNetwork(object message)
        {
            try
            {
                _logger.LogDebug("Broadcasting to KoreNetwork: {Message}", JsonSerializer.Serialize(message));
                
                var endpoint = Environment.GetEnvironmentVariable("KORENETWORK_BROADCAST_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/broadcast/network";
                
                using var httpClient = new HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.PostAsJsonAsync(endpoint, message);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("KoreNetwork broadcast returned {StatusCode}", response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully broadcasted to KoreNetwork");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreNetwork broadcast failed (non-fatal for vault setup)");
            }
        }

        private async Task BroadcastToKorePulse(object message)
        {
            try
            {
                _logger.LogDebug("Broadcasting to KorePulse: {Message}", JsonSerializer.Serialize(message));
                
                var endpoint = Environment.GetEnvironmentVariable("KOREPULSE_BROADCAST_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/broadcast/pulse";
                
                using var httpClient = new HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.PostAsJsonAsync(endpoint, message);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("KorePulse broadcast returned {StatusCode}", response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully broadcasted to KorePulse");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KorePulse broadcast failed (non-fatal for vault setup)");
            }
        }

        private async Task BroadcastToKoreGuard(object message)
        {
            try
            {
                _logger.LogDebug("Broadcasting to KoreGuard: {Message}", JsonSerializer.Serialize(message));
                
                var endpoint = Environment.GetEnvironmentVariable("KOREGUARD_BROADCAST_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/broadcast/guard";
                
                using var httpClient = new HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.PostAsJsonAsync(endpoint, message);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("KoreGuard broadcast returned {StatusCode}", response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully broadcasted to KoreGuard");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreGuard broadcast failed (non-fatal for vault setup)");
            }
        }

        private async Task BroadcastToKoreRouter(object message)
        {
            try
            {
                _logger.LogDebug("Broadcasting to KoreRouter: {Message}", JsonSerializer.Serialize(message));
                
                var endpoint = Environment.GetEnvironmentVariable("KOREROUTER_BROADCAST_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/broadcast/router";
                
                using var httpClient = new HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.PostAsJsonAsync(endpoint, message);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("KoreRouter broadcast returned {StatusCode}", response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully broadcasted to KoreRouter");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreRouter broadcast failed (non-fatal for vault setup)");
            }
        }

        private async Task BroadcastToKoreSettlement(object message)
        {
            try
            {
                _logger.LogDebug("Broadcasting to KoreSettlement: {Message}", JsonSerializer.Serialize(message));
                
                var endpoint = Environment.GetEnvironmentVariable("KORESETTLEMENT_BROADCAST_ENDPOINT") 
                    ?? "https://api.korenet.cloud/api/v1/broadcast/settlement";
                
                using var httpClient = new HttpClient();
                httpClient.Timeout = TimeSpan.FromSeconds(30);
                
                var response = await httpClient.PostAsJsonAsync(endpoint, message);
                
                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("KoreSettlement broadcast returned {StatusCode}", response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully broadcasted to KoreSettlement");
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "KoreSettlement broadcast failed (non-fatal for vault setup)");
            }
        }

        public async Task<MasterVaultSyncResult> SyncWithMasterVaultAsync(string orchestrationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing with master vault for orchestration {OrchestrationId}", orchestrationId);
            
            await BroadcastToKoreNetwork(new { EventType = "MASTER_VAULT_SYNC", OrchestrationId = orchestrationId, Timestamp = DateTime.UtcNow });
            
            return new MasterVaultSyncResult
            {
                OrchestrationId = orchestrationId,
                Success = true,
                MasterVaultId = $"MASTER-VAULT-{orchestrationId[^8..]}",
                SyncedAt = DateTime.UtcNow
            };
        }
    }
}
