using Microsoft.Extensions.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IVaultsOrchestrationService
    {
        Task<VaultOperationResult> OrchestrateVaultCreationAsync(string ownerKoreId, string vaultType, decimal initialBalance, string currency);
        Task<VaultOperationResult> OrchestrateVaultTransferAsync(string sourceVaultId, string targetVaultId, decimal amount);
        Task<VaultOperationResult> OrchestrateVaultSyncAsync(string vaultId);
        Task BroadcastVaultEventAsync(string eventType, object eventData);
    }

    public class VaultsOrchestrationService : IVaultsOrchestrationService
    {
        private readonly ILogger<VaultsOrchestrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IVaultBroadcastService _vaultBroadcastService;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly ICrossModuleValidationService _validationService;
        private readonly IMonitoringIntegrationService _monitoringService;

        public VaultsOrchestrationService(
            ILogger<VaultsOrchestrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IVaultBroadcastService vaultBroadcastService,
            INotificationOrchestrationService notificationService,
            ICrossModuleValidationService validationService,
            IMonitoringIntegrationService monitoringService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _vaultBroadcastService = vaultBroadcastService;
            _notificationService = notificationService;
            _validationService = validationService;
            _monitoringService = monitoringService;
        }

        public async Task<VaultOperationResult> OrchestrateVaultCreationAsync(string ownerKoreId, string vaultType, decimal initialBalance, string currency)
        {
            try
            {
                var vaultKoreId = _koreIdService.GenerateVaultKoreId();
                
                _logger.LogInformation("Orchestrating vault creation: {VaultKoreId} for owner {OwnerKoreId}", vaultKoreId, ownerKoreId);

                await _validationService.ValidateVaultCreationAsync(ownerKoreId, vaultType, initialBalance, currency);

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:VAULT_CREATION", new { vaultId = vaultKoreId, checkType = "VAULT_CREATION", timestamp = DateTime.UtcNow }));

                await _vaultBroadcastService.BroadcastVaultInitialization(vaultKoreId, new VaultInitializationData
                {
                    VaultKoreId = vaultKoreId,
                    OwnerKoreId = ownerKoreId,
                    VaultType = vaultType,
                    InitialBalance = initialBalance,
                    Currency = currency,
                    CreatedAt = DateTime.UtcNow
                });

                await BroadcastVaultEventAsync("VAULT_CREATED", new { vaultKoreId, ownerKoreId, vaultType, initialBalance, currency });

                await _notificationService.NotifyVaultCreatedAsync(vaultKoreId, ownerKoreId);

                await _monitoringService.RecordVaultMetricAsync("vault_created", 1, new { vaultType, currency });

                await _auditTrail.LogAsync("VaultCreationOrchestrated", new { vaultKoreId, ownerKoreId, vaultType, initialBalance, currency });

                return new VaultOperationResult { Success = true, VaultId = vaultKoreId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vault creation orchestration failed");
                throw;
            }
        }

        public async Task<VaultOperationResult> OrchestrateVaultTransferAsync(string sourceVaultId, string targetVaultId, decimal amount)
        {
            try
            {
                _logger.LogInformation("Orchestrating vault transfer: {SourceVaultId} -> {TargetVaultId}, amount {Amount}", 
                    sourceVaultId, targetVaultId, amount);

                var transferKoreId = _koreIdService.GenerateTransactionKoreId();

                await _validationService.ValidateVaultTransferAsync(sourceVaultId, targetVaultId, amount);

                await BroadcastVaultEventAsync("VAULT_TRANSFER", new { transferKoreId, sourceVaultId, targetVaultId, amount });

                await _notificationService.NotifyVaultTransferAsync(transferKoreId, sourceVaultId, targetVaultId, amount);

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:VAULT_TRANSFER", new { transactionId = transferKoreId, checkType = "VAULT_TRANSFER", timestamp = DateTime.UtcNow }));

                await _monitoringService.RecordVaultMetricAsync("vault_transfer", amount, new { sourceVaultId, targetVaultId });

                return new VaultOperationResult { Success = true, VaultId = sourceVaultId, TransactionId = transferKoreId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vault transfer orchestration failed");
                throw;
            }
        }

        public async Task<VaultOperationResult> OrchestrateVaultSyncAsync(string vaultId)
        {
            try
            {
                _logger.LogInformation("Orchestrating vault sync for {VaultId}", vaultId);

                await BroadcastVaultEventAsync("VAULT_SYNC", new { vaultId, timestamp = DateTime.UtcNow });

                return new VaultOperationResult { Success = true, VaultId = vaultId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Vault sync orchestration failed for {VaultId}", vaultId);
                throw;
            }
        }

        public async Task BroadcastVaultEventAsync(string eventType, object eventData)
        {
            await _messageBus.PublishAsync("korenet.vaults", new { EventType = eventType, Data = eventData, Timestamp = DateTime.UtcNow });
            
            await _auditTrail.LogAsync("VaultEventBroadcasted", new { eventType, eventData });
        }
    }

    public class VaultOperationResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; }
        public string TransactionId { get; set; }
        public string Message { get; set; }
    }
}
