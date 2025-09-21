using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreID.Module.Services
{
    public interface IDeploymentIntegrationService
    {
        Task ProcessVaultInitializationAsync(VaultInitializationData data);
        Task EnableBiometricAuthForVaultAsync(string vaultKoreId);
        Task EnableSovereignIdForVaultAsync(string vaultKoreId);
    }

    public class DeploymentIntegrationService : IDeploymentIntegrationService
    {
        private readonly ILogger<DeploymentIntegrationService> _logger;

        public DeploymentIntegrationService(ILogger<DeploymentIntegrationService> logger)
        {
            _logger = logger;
        }

        public async Task ProcessVaultInitializationAsync(VaultInitializationData data)
        {
            if (data.DeploymentConfig != null && data.DeploymentConfig.Layers.KoreID.Active)
            {
<<<<<<< HEAD
                _logger.LogInformation("Processing KoreID integration for vault {VaultKoreId} with deployment {DeploymentId}",
                    data.VaultKoreId, data.DeploymentConfigId);

=======
                _logger.LogInformation("Processing KoreID integration for vault {VaultKoreId} with deployment {DeploymentId}", 
                    data.VaultKoreId, data.DeploymentConfigId);
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                if (data.DeploymentConfig.Layers.KoreID.BiometricAuth)
                {
                    await EnableBiometricAuthForVaultAsync(data.VaultKoreId);
                }
<<<<<<< HEAD

=======
                
>>>>>>> origin/devin/1751987623-production-blockchain-transfers
                if (data.DeploymentConfig.Layers.KoreID.SovereignId)
                {
                    await EnableSovereignIdForVaultAsync(data.VaultKoreId);
                }
            }
        }

        public async Task EnableBiometricAuthForVaultAsync(string vaultKoreId)
        {
            _logger.LogInformation("Enabling biometric authentication for vault {VaultKoreId}", vaultKoreId);
            await Task.CompletedTask;
        }

        public async Task EnableSovereignIdForVaultAsync(string vaultKoreId)
        {
            _logger.LogInformation("Enabling sovereign ID for vault {VaultKoreId}", vaultKoreId);
            await Task.CompletedTask;
        }
    }
}
