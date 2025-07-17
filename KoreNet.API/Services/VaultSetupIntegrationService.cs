using Microsoft.Extensions.Logging;
using Common.Fabric.Services;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;
using System.Linq;

namespace KoreNet.API.Services
{
    public interface IVaultSetupIntegrationService
    {
        Task<VaultSetupResult> InitializeVaultWithDeploymentConfigAsync(VaultSetupRequest request);
        Task<bool> TriggerBankSideActionAsync(string bankName, string action, object payload);
        Task<KrptGenerationResult> GenerateKrptForVaultSetupAsync(string vaultId, KoreNowDeploymentConfig config);
    }

    public class VaultSetupIntegrationService : IVaultSetupIntegrationService
    {
        private readonly ILogger<VaultSetupIntegrationService> _logger;
        private readonly IDeploymentConfigurationService _deploymentConfigService;
        private readonly IVaultBroadcastService _vaultBroadcastService;
        private readonly IKoreIdService _koreIdService;

        public VaultSetupIntegrationService(
            ILogger<VaultSetupIntegrationService> logger,
            IDeploymentConfigurationService deploymentConfigService,
            IVaultBroadcastService vaultBroadcastService,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _deploymentConfigService = deploymentConfigService;
            _vaultBroadcastService = vaultBroadcastService;
            _koreIdService = koreIdService;
        }

        public async Task<VaultSetupResult> InitializeVaultWithDeploymentConfigAsync(VaultSetupRequest request)
        {
            try
            {
                _logger.LogInformation("Initializing vault setup with deployment config {DeploymentId}", request.DeploymentConfigId);

                var deploymentConfig = await _deploymentConfigService.GetDeploymentConfigAsync(request.DeploymentConfigId);
                if (deploymentConfig == null)
                {
                    throw new InvalidOperationException($"Deployment configuration {request.DeploymentConfigId} not found");
                }

                var vaultKoreId = _koreIdService.GenerateVaultKoreId();
                
                var initData = new VaultInitializationData
                {
                    VaultKoreId = vaultKoreId,
                    OwnerKoreId = request.OwnerKoreId,
                    VaultType = request.VaultType,
                    InitialBalance = request.InitialBalance,
                    Currency = request.Currency,
                    CreatedAt = DateTime.UtcNow,
                    CoSigners = request.CoSigners,
                    SignatureThreshold = request.SignatureThreshold,
                    ComplianceLevel = deploymentConfig.Compliance,
                    DeploymentConfigId = request.DeploymentConfigId,
                    DeploymentConfig = deploymentConfig,
                    EnableBankSideGrpc = request.EnableBankSideGrpc,
                    IntegratedBanks = deploymentConfig.GlobalBanks.ToArray()
                };

                await _vaultBroadcastService.BroadcastVaultInitialization(vaultKoreId, initData);

                var krptResult = await GenerateKrptForVaultSetupAsync(vaultKoreId, deploymentConfig);

                if (request.EnableBankSideGrpc)
                {
                    foreach (var bank in deploymentConfig.GlobalBanks.Take(5))
                    {
                        await TriggerBankSideActionAsync(bank, "VAULT_SETUP_NOTIFICATION", new { vaultKoreId, deploymentConfig.DeploymentId });
                    }
                }

                return new VaultSetupResult
                {
                    VaultKoreId = vaultKoreId,
                    DeploymentConfigId = request.DeploymentConfigId,
                    KrptId = krptResult.KrptId,
                    IntegratedSystems = new[] { "KoreID", "KoreNow", "KorePulse", "KRPT" },
                    BankIntegrations = deploymentConfig.GlobalBanks.ToArray(),
                    PaymentSystems = deploymentConfig.PaymentSystems.ToArray(),
                    Status = "INITIALIZED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize vault with deployment config");
                throw;
            }
        }

        public async Task<bool> TriggerBankSideActionAsync(string bankName, string action, object payload)
        {
            try
            {
                _logger.LogInformation("Triggering bank-side action {Action} for {BankName}", action, bankName);
                
                await Task.Delay(100);
                
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trigger bank-side action {Action} for {BankName}", action, bankName);
                return false;
            }
        }

        public async Task<KrptGenerationResult> GenerateKrptForVaultSetupAsync(string vaultId, KoreNowDeploymentConfig config)
        {
            var krptId = $"KRPT-{Guid.NewGuid():N}".ToUpper();
            
            var krptPayload = new
            {
                krpt_header = new
                {
                    version = "v1.0.0",
                    krpt_id = krptId,
                    created_at = DateTime.UtcNow,
                    issuer = "VAULT_SERVICE"
                },
                vault_operation = new
                {
                    vault_id = vaultId,
                    instruction_type = "create",
                    amount = "0.0000",
                    currency = "USD",
                    operation_reference = $"Vault setup with deployment {config.DeploymentId}"
                },
                authorization = new
                {
                    signers = new[] { "SYSTEM" },
                    signature_threshold = 1,
                    authorization_status = "complete"
                },
                deployment_integration = new
                {
                    deployment_id = config.DeploymentId,
                    integrated_banks = config.GlobalBanks,
                    payment_systems = config.PaymentSystems,
                    compliance_level = config.Compliance
                }
            };

            _logger.LogInformation("Generated KRPT {KrptId} for vault setup {VaultId}", krptId, vaultId);

            return new KrptGenerationResult
            {
                KrptId = krptId,
                Payload = krptPayload,
                Status = "GENERATED"
            };
        }
    }

    public class VaultSetupRequest
    {
        public string OwnerKoreId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public decimal InitialBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public string[] CoSigners { get; set; } = Array.Empty<string>();
        public int SignatureThreshold { get; set; } = 1;
        public string DeploymentConfigId { get; set; } = string.Empty;
        public bool EnableBankSideGrpc { get; set; } = true;
    }

    public class VaultSetupResult
    {
        public string VaultKoreId { get; set; } = string.Empty;
        public string DeploymentConfigId { get; set; } = string.Empty;
        public string KrptId { get; set; } = string.Empty;
        public string[] IntegratedSystems { get; set; } = Array.Empty<string>();
        public string[] BankIntegrations { get; set; } = Array.Empty<string>();
        public string[] PaymentSystems { get; set; } = Array.Empty<string>();
        public string Status { get; set; } = string.Empty;
    }

    public class KrptGenerationResult
    {
        public string KrptId { get; set; } = string.Empty;
        public object Payload { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class BankActionRequest
    {
        public string BankName { get; set; } = string.Empty;
        public string Action { get; set; } = string.Empty;
        public object Payload { get; set; }
    }
}
