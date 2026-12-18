using Microsoft.Extensions.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IConfigMapUpdateService
    {
        Task HandleVaultStatusUpdateAsync(string vaultName, string newStatus, object data);
        Task InitializeVaultStatusSubscriptionAsync();
    }

    public class ConfigMapUpdateService : IConfigMapUpdateService
    {
        private readonly ILogger<ConfigMapUpdateService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfigMapVaultService _configMapVaultService;

        public ConfigMapUpdateService(
            ILogger<ConfigMapUpdateService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IConfigMapVaultService configMapVaultService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _configMapVaultService = configMapVaultService;
        }

        public async Task HandleVaultStatusUpdateAsync(string vaultName, string newStatus, object data)
        {
            try
            {
                _logger.LogInformation("Processing vault status update for {VaultName} to {NewStatus}", vaultName, newStatus);

                var mappedStatus = MapOperationToStatus(newStatus);
                if (string.IsNullOrEmpty(mappedStatus))
                {
                    _logger.LogWarning("Unknown operation {Operation} for vault {VaultName}, skipping ConfigMap update", newStatus, vaultName);
                    return;
                }

                var updateResult = await _configMapVaultService.UpdateVaultStatusAsync(vaultName, mappedStatus);

                if (updateResult)
                {
                    await _auditTrail.LogAsync("ConfigMapVaultStatusUpdated", new
                    {
                        VaultName = vaultName,
                        NewStatus = mappedStatus,
                        OriginalOperation = newStatus,
                        Data = data,
                        Timestamp = DateTime.UtcNow
                    });

                    _logger.LogInformation("Successfully updated ConfigMap status for vault {VaultName} to {Status}", vaultName, mappedStatus);
                }
                else
                {
                    _logger.LogWarning("Failed to update ConfigMap status for vault {VaultName}", vaultName);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling vault status update for {VaultName}", vaultName);
            }
        }

        public async Task InitializeVaultStatusSubscriptionAsync()
        {
            try
            {
                _logger.LogInformation("Initializing vault status subscription for ConfigMap updates");

                await _messageBus.SubscribeAsync<dynamic>("vault.operations", async (message) =>
                {
                    try
                    {
                        var vaultId = message.VaultId?.ToString();
                        var operation = message.Operation?.ToString();

                        if (!string.IsNullOrEmpty(vaultId) && !string.IsNullOrEmpty(operation))
                        {
                            await HandleVaultStatusUpdateAsync(vaultId, operation, message.Data);
                        }
                    }
                    catch (Exception ex)
                    {
                        _logger.LogError(ex, "Error processing vault operation message");
                    }
                });

                _logger.LogInformation("Vault status subscription initialized successfully");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize vault status subscription");
            }
        }

        private string MapOperationToStatus(string operation)
        {
            return operation switch
            {
                "PENDING_BANK_ID" => "PENDING_BANK_ID",
                "BANK_ID_CONFIRMED" => "SYNCED",
                "SIGNATURE_COMPLETE" => "SYNCED",
                "SIGNATURE_BLOCKED" => "BLOCKED_SIGNATURES",
                "COMPLIANCE_FAILED" => "BLOCKED_SIGNATURES",
                "LEDGER_UPDATE" => "PENDING_BANK_ID",
                _ => string.Empty
            };
        }
    }
}
