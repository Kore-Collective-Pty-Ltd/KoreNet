using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using KoreNet.API.Models;
using Common.Fabric.Services;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class VaultController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IVaultSetupIntegrationService _vaultSetupIntegrationService;
        private readonly IDeploymentConfigurationService _deploymentConfigService;

        public VaultController(
            IVaultHandler vaultHandler,
            IVaultSetupIntegrationService vaultSetupIntegrationService,
            IDeploymentConfigurationService deploymentConfigService)
        {
            _vaultHandler = vaultHandler;
            _vaultSetupIntegrationService = vaultSetupIntegrationService;
            _deploymentConfigService = deploymentConfigService;
        }

        [HttpGet("{vaultId}/balance")]
        public async Task<IActionResult> GetBalance(Guid vaultId)
        {
            try
            {
                var balance = await _vaultHandler.GetBalanceAsync(vaultId);
                return Ok(new { vaultId, balance });
            }
            catch (KeyNotFoundException)
            {
                return NotFound();
            }
        }

        [HttpPost("{vaultId}/update")]
        public async Task<IActionResult> UpdateBalance(Guid vaultId, [FromBody] UpdateBalanceRequest request)
        {
            try
            {
                await _vaultHandler.UpdateBalanceAsync(vaultId, request.Delta);
                return Ok(new { success = true });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("paylockx")]
        [AllowAnonymous]
        public async Task<IActionResult> CreatePayLockXVault([FromBody] CreatePayLockXVaultRequest request)
        {
            try
            {
                var vaultId = await _vaultHandler.CreatePayLockXVaultAsync(request.OwnerId, request.InitialBalance);
                return Ok(new { vaultId });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/validate-multisig")]
        public async Task<IActionResult> ValidateMultiSignature(Guid vaultId, [FromBody] ValidateMultiSigRequest request)
        {
            try
            {
                var isValid = await _vaultHandler.ValidateMultiSignatureAsync(vaultId, request.Signers, request.Threshold);
                return Ok(new { isValid });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("get-vaults")]
        public async Task<IActionResult> GetVaults()
        {
            try
            {
                var userEmail = User.FindFirst("email")?.Value;
                if (string.IsNullOrEmpty(userEmail))
                {
                    return Unauthorized(new { error = "User email not found in token" });
                }

                var vaultGroups = await _vaultHandler.GetAllVaultsByTypeAsync(userEmail);
                
                var vaults = new List<object>();
                if (vaultGroups is System.Collections.IEnumerable groupEnumerable)
                {
                    foreach (dynamic group in groupEnumerable)
                    {
                        try
                        {
                            if (group?.Value is System.Collections.IEnumerable enumerable)
                        {
                            foreach (dynamic vault in enumerable)
                            {
                                vaults.Add(new
                                {
                                    vaultId = vault?.VaultId ?? "unknown",
                                    ownerId = vault?.OwnerId ?? "unknown",
                                    vaultType = vault?.VaultType ?? "standard",
                                    balance = vault?.Balance ?? 0.0,
                                    currency = vault?.Currency ?? "EUR",
                                    isCallable = true,
                                    insurancePolicy = new
                                    {
                                        policyId = $"ins-{vault?.VaultId ?? "unknown"}",
                                        coverageAmount = (vault?.Balance ?? 0.0) * 2,
                                        policyType = "production_coverage"
                                    },
                                    suretyBond = new
                                    {
                                        bondId = $"bond-{vault?.VaultId ?? "unknown"}",
                                        bondAmount = (vault?.Balance ?? 0.0) * 1.1,
                                        bondType = "production_surety"
                                    },
                                    createdAt = DateTime.UtcNow.ToString("O")
                                });
                            }
                        }
                    }
                    catch (Exception ex)
                    {
                        continue;
                    }
                    }
                }

                return Ok(new { success = true, vaults, totalCount = vaults.Count });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("all-by-type")]
        public async Task<IActionResult> GetAllVaultsByType([FromQuery] string ownerId)
        {
            try
            {
                var vaultGroups = await _vaultHandler.GetAllVaultsByTypeAsync(ownerId);
                return Ok(new { success = true, vaultGroups });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/issue-card")]
        public async Task<IActionResult> IssueCard(Guid vaultId, [FromBody] IssueCardRequest request)
        {
            try
            {
                var cardId = await _vaultHandler.IssueVirtualCardAsync(
                    vaultId, 
                    request.CardType, 
                    request.CardholderName, 
                    request.VaultLinked, 
                    request.SpendingEnabled
                );
                return Ok(new { cardId, cardType = request.CardType, status = "issued", vaultLinked = request.VaultLinked });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/pair-existing-card")]
        public async Task<IActionResult> PairExistingCard(Guid vaultId, [FromBody] PairExistingCardRequest request)
        {
            try
            {
                var cardId = await _vaultHandler.PairExistingCardAsync(
                    vaultId, 
                    request.CardNumber, 
                    request.ExpiryDate, 
                    request.CVV, 
                    request.CardholderName
                );
                return Ok(new { cardId, cardType = "existing_visa", status = "paired", vaultLinked = true });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/pair-existing-card")]
        public async Task<IActionResult> PairExistingCard(Guid vaultId, [FromBody] PairExistingCardRequest request)
        {
            try
            {
                var cardId = await _vaultHandler.PairExistingCardAsync(
                    vaultId, 
                    request.CardNumber, 
                    request.ExpiryDate, 
                    request.CVV, 
                    request.CardholderName
                );
                return Ok(new { cardId, cardType = "existing_visa", status = "paired", vaultLinked = true });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/pair-wallet")]
        public async Task<IActionResult> PairWallet(Guid vaultId, [FromBody] PairWalletRequest request)
        {
            try
            {
                var pairingId = await _vaultHandler.PairTRC20WalletAsync(vaultId, request.WalletAddress, request.WalletType);
                return Ok(new { pairingId, walletAddress = request.WalletAddress, status = "paired" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("create-institutional")]
        public async Task<IActionResult> CreateInstitutionalVault([FromBody] CreateInstitutionalVaultRequest request)
        {
            try
            {
                var result = await _vaultHandler.CreateInstitutionalVaultAsync(
                    request.OwnerId, 
                    request.InitialBalance, 
                    request.VaultType, 
                    request.Jurisdiction,
                    request.WeeklyLimit,
                    request.AuthorizedSigners,
                    request.MultiSigThreshold,
                    request.RegulatoryComplianceLevel
                );
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/pair-bank-account")]
        public async Task<IActionResult> PairBankAccount(Guid vaultId, [FromBody] BankAccountPairingRequest request)
        {
            try
            {
                var pairingId = await _vaultHandler.PairBankAccountAsync(vaultId, request);
                return Ok(new { pairingId, status = "paired" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/card-transaction")]
        public async Task<IActionResult> ProcessCardTransaction(Guid vaultId, [FromBody] CardTransactionRequest request)
        {
            try
            {
                var result = await _vaultHandler.ProcessCardTransactionAsync(vaultId, request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("{vaultId}/transfer-usdt")]
        public async Task<IActionResult> TransferUSDT(Guid vaultId, [FromBody] USDTTransferRequest request)
        {
            try
            {
                var transferId = await _vaultHandler.TransferUSDTAsync(vaultId, request.ToAddress, request.Amount, request.Signers);
                return Ok(new { transferId, amount = request.Amount, currency = "USDT", status = "completed" });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpGet("{vaultId}/paired-wallet-balances")]
        public async Task<IActionResult> GetPairedWalletBalances(Guid vaultId, [FromQuery] string[] walletAddresses = null)
        {
            try
            {
                var walletBalances = await _vaultHandler.GetPairedWalletBalancesAsync(vaultId, walletAddresses);
                return Ok(new { vaultId, walletBalances });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("verify-sasfin-ledger")]
        public async Task<IActionResult> VerifySasfinLedger([FromBody] LedgerVerificationRequest request)
        {
            try
            {
                var result = await _vaultHandler.VerifySasfinLedgerAsync(request.VaultId, request.TransactionId, request.Amount);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }


        [HttpGet("{vaultId}/aggregated-balance")]
        public async Task<IActionResult> GetAggregatedVaultBalance(
            Guid vaultId,
            [FromQuery] bool includePairedWallets = true,
            [FromQuery] bool includePending = false)
        {
            try
            {
                var aggregatedBalance = await _vaultHandler.GetAggregatedVaultBalanceAsync(vaultId, includePairedWallets, includePending);
                return Ok(aggregatedBalance);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("verify-standard-bank-ledger")]
        public async Task<IActionResult> VerifyStandardBankLedger([FromBody] LedgerVerificationRequest request)
        {
            try
            {
                var result = await _vaultHandler.VerifyStandardBankLedgerAsync(request.VaultId, request.TransactionId, request.Amount);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("create-sasfin-vault")]
        public async Task<IActionResult> CreateSasfinVault([FromBody] SasfinVaultCreationRequest request)
        {
            try
            {
                var result = await _vaultHandler.CreateSasfinBankVaultAsync(request.AccountNumber, request.InitialBalance, request.VaultType);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("setup-with-deployment-config")]
        public async Task<IActionResult> SetupVaultWithDeploymentConfig([FromBody] VaultSetupRequest request)
        {
            try
            {
                var result = await _vaultSetupIntegrationService.InitializeVaultWithDeploymentConfigAsync(request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("trigger-bank-action")]
        public async Task<IActionResult> TriggerBankSideAction([FromBody] BankActionRequest request)
        {
            try
            {
                var success = await _vaultSetupIntegrationService.TriggerBankSideActionAsync(request.BankName, request.Action, request.Payload);
                return Ok(new { success, bankName = request.BankName, action = request.Action });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("store-deployment-config")]
        public async Task<IActionResult> StoreDeploymentConfig([FromBody] KoreNowDeploymentConfig config)
        {
            try
            {
                var success = await _deploymentConfigService.StoreDeploymentConfigAsync(config);
                return Ok(new { success, deploymentId = config.DeploymentId });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }

        [HttpPost("reinitialize-absa-vault")]
        public async Task<IActionResult> ReinitializeAbsaVault([FromBody] AbsaVaultReinitializationRequest request)
        {
            try
            {
                var kcsaVaultId = Guid.Parse("550e8400-e29b-41d4-a716-446655440000");

                var vaultSetupRequest = new VaultSetupRequest
                {
                    OwnerKoreId = "KCSA-500B-EUR-VAULT",
                    VaultType = "sovereign_surety_vault",
                    InitialBalance = 500000000000m,
                    Currency = "EUR",
                    CoSigners = new[] { "General Benjii", "BW Maiden" },
                    SignatureThreshold = 2,
                    DeploymentConfigId = "ABSA-SOVEREIGN-INTEGRATION",
                    EnableBankSideGrpc = true
                };

                var initResult = await _vaultSetupIntegrationService.InitializeVaultWithDeploymentConfigAsync(vaultSetupRequest);

                await _vaultSetupIntegrationService.TriggerBankSideActionAsync("ABSA", "VAULT_REINITIALIZATION", new
                {
                    vaultId = kcsaVaultId,
                    capacity = "500B EUR",
                    purpose = request.Purpose,
                    drawdownManagement = request.EnableDrawdownManagement,
                    immediatePayAndClear = request.EnableImmediatePayAndClear,
                    authorizedSigners = request.AuthorizedSigners,
                    integrationLevel = "full_drawdown_control",
                    settlementMode = "T+0"
                });

                await _vaultSetupIntegrationService.TriggerBankSideActionAsync("Standard Bank", "VAULT_INTEGRATION_SETUP", new
                {
                    vaultId = kcsaVaultId,
                    swiftCode = "SBZAZAJJ",
                    capacity = "25B ZAR",
                    pairingReference = "KCSA-VAULT-500B-EUR",
                    drawdownEnabled = request.EnableDrawdownManagement,
                    immediateSettlement = request.EnableImmediatePayAndClear
                });

                return Ok(new AbsaVaultReinitializationResult
                {
                    Success = true,
                    VaultId = kcsaVaultId.ToString(),
                    KrptId = initResult.KrptId,
                    AbsaIntegrationStatus = "active",
                    StandardBankPairingStatus = "active",
                    DrawdownManagementEnabled = request.EnableDrawdownManagement,
                    ImmediatePayAndClearEnabled = request.EnableImmediatePayAndClear,
                    Capacity = "500B EUR",
                    AuthorizedSigners = request.AuthorizedSigners,
                    Message = "ABSA vault successfully reinitialized with bank system integration for immediate pay and clear drawdown management"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new AbsaVaultReinitializationResult
                {
                    Success = false,
                    Error = ex.Message
                });
            }
        }
    }

    public class UpdateBalanceRequest
    {
        public double Delta { get; set; }
    }

    public class CreatePayLockXVaultRequest
    {
        public string OwnerId { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
        public string Currency { get; set; } = "EUR";
        public string VaultName { get; set; } = string.Empty;
        public int MultiSigThreshold { get; set; } = 2;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    }

    public class ValidateMultiSigRequest
    {
        public string[] Signers { get; set; } = Array.Empty<string>();
        public int Threshold { get; set; }
    }

    public class IssueCardRequest
    {
        public string CardType { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public bool VaultLinked { get; set; } = false;
        public bool SpendingEnabled { get; set; } = false;
    }

    public class PairWalletRequest
    {
        public string WalletAddress { get; set; } = string.Empty;
        public string WalletType { get; set; } = "TRC20";
    }

    public class USDTTransferRequest
    {
        public string ToAddress { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string[] Signers { get; set; } = Array.Empty<string>();
    }

    public class LedgerVerificationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public double Amount { get; set; }
    }

    public class SasfinVaultCreationRequest
    {
        public string AccountNumber { get; set; } = string.Empty;
        public double InitialBalance { get; set; }
        public string VaultType { get; set; } = string.Empty;
    }

    public class PairExistingCardRequest
    {
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public string CardType { get; set; } = "visa";
        public bool VaultLinked { get; set; } = true;
        public bool SpendingEnabled { get; set; } = true;
    }
}
