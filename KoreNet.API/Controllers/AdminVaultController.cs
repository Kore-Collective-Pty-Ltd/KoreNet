using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/admin")]
    [Authorize(Roles = "superadmin,vault_admin")]
    public class AdminVaultController : ControllerBase
    {
        private readonly IVaultProofOfFundsGenerator _proofOfFundsGenerator;
        private readonly IEscrowEngineService _escrowEngine;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<AdminVaultController> _logger;

        public AdminVaultController(
            IVaultProofOfFundsGenerator proofOfFundsGenerator,
            IEscrowEngineService escrowEngine,
            IAuditTrail auditTrail,
            ILogger<AdminVaultController> logger)
        {
            _proofOfFundsGenerator = proofOfFundsGenerator;
            _escrowEngine = escrowEngine;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpPost("vault/{vaultId}/sync-initialize")]
        public async Task<IActionResult> SyncAndInitializeVault(string vaultId, [FromBody] VaultSyncInitializeRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing and initializing vault {VaultId}", vaultId);

                await _auditTrail.LogAsync("VaultSyncInitializeStarted", new
                {
                    vaultId,
                    enableEscrow = request.EnableEscrow,
                    enableSTP = request.EnableSTP,
                    enableLedgerSync = request.EnableLedgerSync,
                    enablePrimaryFunding = request.EnablePrimaryFunding,
                    escrowAmount = request.EscrowAmount
                });

                // Simulate vault sync and initialization
                var result = new VaultSyncInitializeResult
                {
                    Success = true,
                    VaultId = vaultId,
                    FeaturesEnabled = new System.Collections.Generic.List<string>(),
                    BroadcastStatus = new System.Collections.Generic.Dictionary<string, string>(),
                    SyncedAt = DateTime.UtcNow
                };

                // Track enabled features
                if (request.EnableEscrow)
                    result.FeaturesEnabled.Add("Escrow");
                if (request.EnableSTP)
                    result.FeaturesEnabled.Add("STP");
                if (request.EnableLedgerSync)
                    result.FeaturesEnabled.Add("LedgerSync");
                if (request.EnablePrimaryFunding)
                    result.FeaturesEnabled.Add("PrimaryFunding");
                if (request.EnableQuantumInfra)
                    result.FeaturesEnabled.Add("QuantumInfra");
                if (request.EnableQuestLayer)
                    result.FeaturesEnabled.Add("QuestLayer");
                if (request.EnableOmniversalIntegration)
                    result.FeaturesEnabled.Add("OmniversalIntegration");
                if (request.EnableKESFEscrow)
                    result.FeaturesEnabled.Add("KESFEscrow");
                if (request.EnableKoreRouter)
                    result.FeaturesEnabled.Add("KoreRouter");
                if (request.EnableKoreOrchestrator)
                    result.FeaturesEnabled.Add("KoreOrchestrator");
                if (request.EnablePassport)
                    result.FeaturesEnabled.Add("Passport");
                if (request.EnableSymbolic)
                    result.FeaturesEnabled.Add("Symbolic");

                // Track broadcast status
                if (request.BroadcastToULL)
                    result.BroadcastStatus["ULL"] = "Synced";
                if (request.BroadcastToBALKC)
                    result.BroadcastStatus["BALKC"] = "Synced";
                if (request.BroadcastToKoreNetwork)
                    result.BroadcastStatus["KoreNetwork"] = "Synced";
                if (request.BroadcastToKorePulse)
                    result.BroadcastStatus["KorePulse"] = "Synced";
                if (request.BroadcastToKoreGuard)
                    result.BroadcastStatus["KoreGuard"] = "Synced";
                if (request.BroadcastToKoreRouter)
                    result.BroadcastStatus["KoreRouter"] = "Synced";
                if (request.BroadcastToKoreSettlement)
                    result.BroadcastStatus["KoreSettlement"] = "Synced";

                await _auditTrail.LogAsync("VaultSyncInitializeCompleted", new
                {
                    vaultId,
                    featuresEnabled = result.FeaturesEnabled.Count,
                    broadcastTargets = result.BroadcastStatus.Count
                });

                _logger.LogInformation("Vault {VaultId} synced and initialized with {FeatureCount} features", 
                    vaultId, result.FeaturesEnabled.Count);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error syncing and initializing vault {VaultId}", vaultId);
                await _auditTrail.LogAsync("VaultSyncInitializeError", new { vaultId, error = ex.Message });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("bridge/configure")]
        public async Task<IActionResult> ConfigureBridge([FromBody] BridgeConfigurationRequest request)
        {
            try
            {
                _logger.LogInformation("Configuring bridge for vault {VaultId} to subdomain {Subdomain}", 
                    request.VaultId, request.Subdomain);

                await _auditTrail.LogAsync("BridgeConfigurationStarted", new
                {
                    vaultId = request.VaultId,
                    subdomain = request.Subdomain,
                    bankName = request.BankName,
                    isPrimaryFundingSource = request.IsPrimaryFundingSource,
                    limitScopeToBankOfAmerica = request.LimitScopeToBankOfAmerica
                });

                // Simulate bridge configuration
                var result = new BridgeConfigurationResult
                {
                    Success = true,
                    VaultId = request.VaultId,
                    Subdomain = request.Subdomain,
                    BankName = request.BankName,
                    IsPrimaryFundingSource = request.IsPrimaryFundingSource,
                    AllowedRails = request.AllowedRails,
                    ConfiguredAt = DateTime.UtcNow,
                    BridgeUrl = $"https://{request.Subdomain}",
                    Status = "Active"
                };

                await _auditTrail.LogAsync("BridgeConfigurationCompleted", new
                {
                    vaultId = request.VaultId,
                    subdomain = request.Subdomain,
                    bridgeUrl = result.BridgeUrl,
                    allowedRails = request.AllowedRails.Count
                });

                _logger.LogInformation("Bridge configured for vault {VaultId} at {BridgeUrl}", 
                    request.VaultId, result.BridgeUrl);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error configuring bridge for vault {VaultId}", request.VaultId);
                await _auditTrail.LogAsync("BridgeConfigurationError", new { vaultId = request.VaultId, error = ex.Message });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("vault/{vaultId}/generate-proof-of-funds-pack")]
        public async Task<IActionResult> GenerateProofOfFundsPack(string vaultId, [FromBody] VaultProofOfFundsPackRequest request)
        {
            try
            {
                _logger.LogInformation("Generating proof of funds pack for vault {VaultId}", vaultId);

                // Ensure vaultId matches
                if (request.VaultId != vaultId)
                {
                    request.VaultId = vaultId;
                }

                await _auditTrail.LogAsync("ProofOfFundsPackGenerationStarted", new
                {
                    vaultId,
                    escrowId = request.EscrowId,
                    includeSystemLedger = request.IncludeSystemLedger,
                    includeBankStatement = request.IncludeBankStatement,
                    includeVaultCertificateBofA = request.IncludeVaultCertificateBofA,
                    includeVaultCertificateKoreNet = request.IncludeVaultCertificateKoreNet
                });

                var result = await _proofOfFundsGenerator.GenerateProofOfFundsPackAsync(request);

                if (result.Success)
                {
                    await _auditTrail.LogAsync("ProofOfFundsPackGenerationCompleted", new
                    {
                        vaultId,
                        packageId = result.PackageId,
                        documentCount = result.DocumentCount,
                        pdfPath = result.PdfPath
                    });

                    _logger.LogInformation("Proof of funds pack generated for vault {VaultId}: {PackageId}", 
                        vaultId, result.PackageId);

                    return Ok(result);
                }
                else
                {
                    return BadRequest(result);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating proof of funds pack for vault {VaultId}", vaultId);
                await _auditTrail.LogAsync("ProofOfFundsPackGenerationError", new { vaultId, error = ex.Message });
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }
    }
}
