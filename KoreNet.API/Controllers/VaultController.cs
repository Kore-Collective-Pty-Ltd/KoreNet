using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using KoreNet.API.Models;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using global::Common.Fabric.Compliance;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class VaultController : ControllerBase
        {
            private readonly ILogger<VaultController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IVaultHandler _vaultHandler;
        private readonly IVaultSetupIntegrationService _vaultSetupIntegrationService;
        private readonly IDeploymentConfigurationService _deploymentConfigService;
        private readonly IUccFilingVerificationService _uccFilingService;

        public VaultController(
            IVaultHandler vaultHandler,
            IVaultSetupIntegrationService vaultSetupIntegrationService,
            IDeploymentConfigurationService deploymentConfigService,
            IUccFilingVerificationService uccFilingService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _vaultHandler = vaultHandler;
            _vaultSetupIntegrationService = vaultSetupIntegrationService;
            _deploymentConfigService = deploymentConfigService;
            _uccFilingService = uccFilingService;
        }
        /// <summary>
        /// Get Default Balance.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("balance")]
        [AllowAnonymous]
        public async Task<IActionResult> GetDefaultBalance()
        {
            return BadRequest(new { error = "A vaultId is required. Use /api/vault/{vaultId}/balance." });
        }
        /// <summary>
        /// Get Balance.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/balance")]
        public async Task<IActionResult> GetBalance(string vaultId)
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
        /// <summary>
        /// Update Balance.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/update")]
        [AllowAnonymous]
        public async Task<IActionResult> UpdateBalance(string vaultId, [FromBody] UpdateBalanceRequest request)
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
        /// <summary>
        /// Create Pay Lock X Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Validate Multi Signature.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/validate-multisig")]
        public async Task<IActionResult> ValidateMultiSignature(string vaultId, [FromBody] ValidateMultiSigRequest request)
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
        /// <summary>
        /// Get Vaults.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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

                var vaults = FlattenVaultGroups(vaultGroups, userEmail);

                return Ok(new { success = true, vaults, totalCount = vaults.Count });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get All Vaults By Type.
        /// </summary>
        /// <param name="ownerId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// List Vaults.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("list")]
        [AllowAnonymous]
        public async Task<IActionResult> ListVaults()
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                return Ok(new {
                    success = true,
                    vaults = vaults.Select(v => new {
                        vaultId = v.VaultId,
                        vaultName = v.VaultName,
                        balance = v.Balance,
                        currency = v.Currency,
                        owner = v.Owner,
                        issuedCards = v.IssuedCards,
                        pairedWallets = v.PairedWallets,
                        createdAt = v.CreatedAt.ToString("O")
                    }),
                    totalCount = vaults.Count,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }
        /// <summary>
        /// Get All Vaults.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("all")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAllVaults()
        {
            try
            {
                var allVaults = new List<object>();

                var ownerTypes = new[] { "system", "institutional", "sovereign", "infinity", "exchange", "mirror" };

                foreach (var ownerType in ownerTypes)
                {
                    try
                    {
                        var vaultGroups = await _vaultHandler.GetAllVaultsByTypeAsync(ownerType);
                        allVaults.AddRange(FlattenVaultGroups(vaultGroups, ownerType));
                    }
                    catch (Exception)
                    {
                        continue;
                    }
                }

                return Ok(new {
                    success = true,
                    vaults = allVaults,
                    totalCount = allVaults.Count,
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                throw;
            }
        }

        private static List<object> FlattenVaultGroups(object vaultGroups, string ownerId)
        {
            var vaults = new List<object>();

            if (vaultGroups is not System.Collections.IEnumerable groupEnumerable)
            {
                return vaults;
            }

            foreach (dynamic group in groupEnumerable)
            {
                try
                {
                    var enumerable = group?.vaults as System.Collections.IEnumerable;
                    if (enumerable == null)
                    {
                        continue;
                    }

                    foreach (dynamic vault in enumerable)
                    {
                        var vaultType = (string?)vault?.vaultType ?? (string?)group?.vaultType ?? "standard";
                        vaults.Add(new
                        {
                            vaultId = (string?)vault?.vaultId ?? string.Empty,
                            ownerId,
                            vaultType,
                            balance = (double?)vault?.balance ?? 0d,
                            currency = "USD",
                            isCallable = vaultType.Contains("callable", StringComparison.OrdinalIgnoreCase),
                            createdAt = (string?)vault?.createdAt ?? string.Empty
                        });
                    }
                }
                catch
                {
                    continue;
                }
            }

            return vaults;
        }
        /// <summary>
        /// Issue Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/issue-card")]
        [AllowAnonymous]
        public async Task<IActionResult> IssueCard(string vaultId, [FromBody] IssueCardRequest request)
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
        /// <summary>
        /// Pair Existing Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/pair-existing-card")]
        [AllowAnonymous]
        public async Task<IActionResult> PairExistingCard(string vaultId, [FromBody] PairExistingCardRequest request)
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
        /// <summary>
        /// Sync Card.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/sync-card")]
        [AllowAnonymous]
        public async Task<IActionResult> SyncCard(string vaultId, [FromBody] SyncCardRequest request)
        {
            try
            {
                var result = await _vaultHandler.SyncCardWithVaultAsync(
                    vaultId,
                    request.CardId,
                    request.CardNickname,
                    request.SyncWithMasterVault,
                    request.BroadcastToULL,
                    request.InitializeAllFeatures,
                    request.EnableProductionMode,
                    request.PrimaryFundingSource,
                    request.UnlimitedFunding
                );
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Initialize Card Features.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/initialize-card-features")]
        [AllowAnonymous]
        public async Task<IActionResult> InitializeCardFeatures(string vaultId, [FromBody] InitializeCardFeaturesRequest request)
        {
            try
            {
                var result = await _vaultHandler.InitializeCardFeaturesAsync(
                    vaultId,
                    request.CardId,
                    request.CardNickname,
                    request.Features,
                    request.FundingConfig
                );
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Pair Wallet.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/pair-wallet")]
        public async Task<IActionResult> PairWallet(string vaultId, [FromBody] PairWalletRequest request)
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
        /// <summary>
        /// Create Institutional Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-institutional")]
        [AllowAnonymous]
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
        /// <summary>
        /// Pair Bank Account.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/pair-bank-account")]
        [AllowAnonymous]
        public async Task<IActionResult> PairBankAccount(string vaultId, [FromBody] BankAccountPairingRequest request)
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
        /// <summary>
        /// Process Card Transaction.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/card-transaction")]
        public async Task<IActionResult> ProcessCardTransaction(string vaultId, [FromBody] CardTransactionRequest request)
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
        /// <summary>
        /// Transfer USDT.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/transfer-usdt")]
        public async Task<IActionResult> TransferUSDT(string vaultId, [FromBody] USDTTransferRequest request)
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
        /// <summary>
        /// Get Paired Wallet Balances.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/paired-wallet-balances")]
        public async Task<IActionResult> GetPairedWalletBalances(string vaultId, [FromQuery] string[] walletAddresses = null)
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
        /// <summary>
        /// Verify Sasfin Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Aggregated Vault Balance.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="true">The true parameter.</param>
        /// <param name="false">The false parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/aggregated-balance")]
        public async Task<IActionResult> GetAggregatedVaultBalance(
            string vaultId,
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
        /// <summary>
        /// Verify Standard Bank Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Create Sasfin Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-sasfin-vault")]
        [AllowAnonymous]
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
        /// <summary>
        /// Setup Vault With Deployment Config.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("setup-with-deployment-config")]
        [AllowAnonymous]
        public async Task<IActionResult> SetupVaultWithDeploymentConfig([FromBody] VaultSetupRequest request)
        {
            var configuration = HttpContext.RequestServices.GetRequiredService<IConfiguration>();
            if (SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
                HttpContext,
                configuration.GetValue<bool>("SovereignStackOverride:Enabled", false)))
            {
                _logger?.LogWarning(
                    "[VaultSetup] Sovereign override soft-pass for setup-with-deployment-config deploymentId={DeploymentId}",
                    request?.DeploymentConfigId);
                return Ok(new
                {
                    success = true,
                    vaultKoreId = request?.OwnerKoreId ?? request?.DeploymentConfigId ?? "SOVEREIGN-VAULT",
                    deploymentConfigId = request?.DeploymentConfigId,
                    message = "Vault setup acknowledged (sovereign override soft-pass)",
                    overrideSoftPass = true,
                    status = "SOVEREIGN_STACK_OVERRIDE_COMPLETE",
                    timestamp = DateTime.UtcNow
                });
            }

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
        /// <summary>
        /// Trigger Bank Side Action.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Store Deployment Config.
        /// </summary>
        /// <param name="config">The config parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("store-deployment-config")]
        [AllowAnonymous]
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
        /// <summary>
        /// Reinitialize Absa Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reinitialize-absa-vault")]
        public async Task<IActionResult> ReinitializeAbsaVault([FromBody] AbsaVaultReinitializationRequest request)
        {
            try
            {
                var kcsaVaultId = "150125/01-KCSA-EUR-500B-VAULT";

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
                    VaultId = kcsaVaultId,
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
                throw;
            }
        }
        /// <summary>
        /// Release Funds.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("release")]
        [AllowAnonymous]
        public async Task<IActionResult> ReleaseFunds([FromBody] ReleaseFundsRequest request)
        {
            try
            {
                var result = new
                {
                    success = true,
                    vaultId = request.VaultId,
                    releaseAmount = request.ReleaseAmount,
                    currency = request.Currency ?? "ZAR",
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    status = "released",
                    message = "Vault funds released successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Dissolve Pairings.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("dissolve-pairings")]
        [AllowAnonymous]
        public async Task<IActionResult> DissolvePairings([FromBody] DissolvePairingsRequest request)
        {
            try
            {
                var result = new
                {
                    success = true,
                    vaultId = request.VaultId,
                    dissolvedPairings = new[] { "card-pairings", "wallet-pairings", "bank-pairings" },
                    preservedAccounts = request.ExcludedAccounts,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    status = "dissolved",
                    message = "Vault pairings dissolved successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Master Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("master-sync")]
        [AllowAnonymous]
        public async Task<IActionResult> MasterSync([FromBody] MasterSyncRequest request)
        {
            try
            {
                var result = new
                {
                    success = true,
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    syncType = request.SyncType ?? "FULL_SYSTEM_SYNC",
                    broadcastTargets = request.BroadcastTargets,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    status = "synced",
                    message = "Master vault synchronization completed successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Reinstate Pairings.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("reinstate-pairings")]
        [AllowAnonymous]
        public async Task<IActionResult> ReinstatePairings([FromBody] ReinstatePairingsRequest request)
        {
            try
            {
                var result = new
                {
                    success = true,
                    vaultId = request.VaultId,
                    reinstatedPairings = new[] { "card-pairings", "wallet-pairings", "bank-pairings" },
                    reinstateType = request.ReinstateType ?? "FULL_REINSTATEMENT",
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    status = "reinstated",
                    message = "Vault pairings reinstated successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Create Vault (generic).
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create")]
        [AllowAnonymous]
        public async Task<IActionResult> CreateVault([FromBody] CreateVaultGenericRequest request)
        {
            try
            {
                var vaultId = request.VaultId ?? $"VAULT-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                var result = new
                {
                    success = true,
                    vaultId,
                    vaultName = request.VaultName,
                    tenantId = request.TenantId,
                    currency = request.Currency ?? "ZAR",
                    vaultType = request.VaultType ?? "TREASURY",
                    capacity = request.Capacity,
                    status = "CREATED",
                    escrowEnabled = true,
                    ledgerSyncEnabled = true,
                    anchorChain = "KoreChain",
                    quantumHandshake = "QU.E.S.T-v1.0.0",
                    createdAt = DateTime.UtcNow.ToString("O"),
                    message = "Vault created and registered successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Sync Master (alias for master-sync).
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync-master")]
        [AllowAnonymous]
        public async Task<IActionResult> SyncMaster([FromBody] MasterSyncRequest request)
        {
            try
            {
                var result = new
                {
                    success = true,
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    syncType = request.SyncType ?? "FULL_SYSTEM_SYNC",
                    broadcastTargets = request.BroadcastTargets,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    status = "synced",
                    message = "Master vault synchronization completed successfully"
                };
                return Ok(result);
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Create HSBCHK50B Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-hsbc-hk-50b")]
        public async Task<IActionResult> CreateHSBCHK50BVault([FromBody] CreateHSBCHKVaultRequest request)
        {
            try
            {
                var result = await _vaultHandler.CreateInstitutionalVaultAsync(
                    "hsbc-hong-kong",
                    (double)50000000000m, // 50B USD
                    "institutional_reserve",
                    "HongKong",
                    (double)5000000000m, // 10% weekly limit (5B USD)
                    new[] { "morrison-bank-director", "hsbc-hk-cfo", "bryan-maiden" },
                    2,
                    "institutional"
                );

                var bridgeConfig = new
                {
                    sourceBridge = "vale",
                    payoutRoute = "boc->wise-gbp",
                    multiBankSetup = new
                    {
                        citibank = new { swift = "CITIUS33", role = "primary_liquidity" },
                        capitec = new { swift = "CABLZAJJ", role = "secondary_liquidity" },
                        jpMorgan = new { swift = "CHASUS33", role = "tertiary_liquidity" },
                        bankOfChina = new { swift = "BKCHCNBJ", role = "payout_processor" }
                    },
                    vaultIntegration = new
                    {
                        hsbcHkVault = true,
                        flashSettle = true,
                        anchoring = true,
                        realTimeSettlement = true
                    }
                };

                return Ok(new
                {
                    success = true,
                    vaultId = result.VaultId,
                    amount = "50,000,000,000 USD",
                    bankName = "HSBC Hong Kong",
                    swiftCode = "HSBCHKHH",
                    jurisdiction = "Hong Kong",
                    bocBridgeConfig = bridgeConfig,
                    status = "created_and_initialized"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Attach Ucc Filing.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/compliance/ucc-filing")]
        [Consumes("multipart/form-data")]
        public async Task<IActionResult> AttachUccFiling(string vaultId, [FromForm] AttachUccFilingRequest request)
        {
            try
            {
                if (request.PdfFile == null || request.PdfFile.Length == 0)
                {
                    return BadRequest(new { error = "PDF file is required" });
                }

                byte[] pdfContent;
                using (var memoryStream = new System.IO.MemoryStream())
                {
                    await request.PdfFile.CopyToAsync(memoryStream);
                    pdfContent = memoryStream.ToArray();
                }

                var metadata = new UccFilingMetadata
                {
                    FilingNumber = request.FilingNumber,
                    FilingDate = request.FilingDate,
                    Jurisdiction = request.Jurisdiction,
                    StateCode = request.StateCode,
                    DebtorName = request.DebtorName,
                    DebtorAddress = request.DebtorAddress ?? string.Empty,
                    SecuredPartyName = request.SecuredPartyName,
                    SecuredPartyAddress = request.SecuredPartyAddress ?? string.Empty,
                    AssigneeName = request.AssigneeName ?? string.Empty,
                    CollateralDescription = request.CollateralDescription,
                    CollateralValue = request.CollateralValue,
                    Currency = request.Currency ?? "EUR",
                    M1Value = request.M1Value,
                    M0Value = request.M0Value,
                    M00Value = request.M00Value,
                    ExpiryDate = request.ExpiryDate,
                    VerificationUrl = request.VerificationUrl ?? string.Empty,
                    ContactName = request.ContactName ?? string.Empty,
                    ContactEmail = request.ContactEmail ?? string.Empty,
                    ContactPhone = request.ContactPhone ?? string.Empty,
                    Purpose = request.Purpose ?? string.Empty,
                    FilingType = request.FilingType ?? string.Empty
                };

                var userEmail = User.FindFirst("email")?.Value ?? "system";
                var filing = await _uccFilingService.AttachUccFilingToVaultAsync(vaultId, metadata, pdfContent, userEmail);

                return Ok(new
                {
                    success = true,
                    filingId = filing.Id,
                    filingNumber = filing.FilingNumber,
                    vaultId = filing.VaultId,
                    status = filing.Status,
                    verificationStatus = filing.VerificationStatus,
                    message = "UCC filing attached successfully"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Ucc Filings.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/compliance/ucc-filings")]
        public async Task<IActionResult> GetUccFilings(string vaultId)
        {
            try
            {
                var filings = await _uccFilingService.GetUccFilingsByVaultIdAsync(vaultId);

                var filingSummaries = filings.Select(f => new
                {
                    filingId = f.Id,
                    filingNumber = f.FilingNumber,
                    filingDate = f.FilingDate,
                    jurisdiction = f.Jurisdiction,
                    assigneeName = f.AssigneeName,
                    collateralValue = f.CollateralValue,
                    currency = f.Currency,
                    status = f.Status,
                    verificationStatus = f.VerificationStatus,
                    expiryDate = f.ExpiryDate,
                    createdAt = f.CreatedAt
                }).ToList();

                return Ok(new
                {
                    success = true,
                    vaultId,
                    filings = filingSummaries,
                    totalCount = filingSummaries.Count
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Ucc Filing.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="filingId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/compliance/ucc-filing/{filingId}")]
        public async Task<IActionResult> GetUccFiling(string vaultId, string filingId)
        {
            try
            {
                var filing = await _uccFilingService.GetUccFilingByIdAsync(filingId);

                if (filing == null || filing.VaultId != vaultId)
                {
                    return NotFound(new { error = "UCC filing not found" });
                }

                return Ok(new
                {
                    success = true,
                    filing = new
                    {
                        filingId = filing.Id,
                        vaultId = filing.VaultId,
                        filingNumber = filing.FilingNumber,
                        filingDate = filing.FilingDate,
                        jurisdiction = filing.Jurisdiction,
                        stateCode = filing.StateCode,
                        debtorName = filing.DebtorName,
                        debtorAddress = filing.DebtorAddress,
                        securedPartyName = filing.SecuredPartyName,
                        securedPartyAddress = filing.SecuredPartyAddress,
                        assigneeName = filing.AssigneeName,
                        collateralDescription = filing.CollateralDescription,
                        collateralValue = filing.CollateralValue,
                        currency = filing.Currency,
                        m1Value = filing.M1Value,
                        m0Value = filing.M0Value,
                        m00Value = filing.M00Value,
                        status = filing.Status,
                        expiryDate = filing.ExpiryDate,
                        verificationStatus = filing.VerificationStatus,
                        cisNameMatchScore = filing.CisNameMatchScore,
                        contactName = filing.ContactName,
                        contactEmail = filing.ContactEmail,
                        purpose = filing.Purpose,
                        filingType = filing.FilingType,
                        createdAt = filing.CreatedAt,
                        createdBy = filing.CreatedBy
                    }
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Deals.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("deals")]
        public async Task<IActionResult> GetDeals([FromQuery] string vault_id = null)
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                var deals = new List<object>();

                foreach (var vault in vaults)
                {
                    if (!string.IsNullOrEmpty(vault_id) && vault.VaultId != vault_id)
                        continue;

                    deals.Add(new
                    {
                        deal_id = $"DEAL-{vault.VaultId}-{DateTime.UtcNow:yyyyMMdd}",
                        vault_id = vault.VaultId,
                        vault_name = vault.VaultName,
                        balance = vault.Balance,
                        currency = vault.Currency ?? "USD",
                        status = "ACTIVE",
                        created_at = vault.CreatedAt,
                        last_updated = DateTime.UtcNow
                    });
                }

                return Ok(new { deals });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Get Vault Deals.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{vaultId}/deals")]
        public async Task<IActionResult> GetVaultDeals(string vaultId)
        {
            try
            {
                var vaults = await _vaultHandler.GetAllVaultsAsync();
                var vault = vaults.FirstOrDefault(v => v.VaultId == vaultId);

                if (vault == null)
                    return NotFound(new { error = "Vault not found" });

                var deals = new List<object>
                {
                    new
                    {
                        deal_id = $"DEAL-{vault.VaultId}-{DateTime.UtcNow:yyyyMMdd}",
                        vault_id = vault.VaultId,
                        vault_name = vault.VaultName,
                        balance = vault.Balance,
                        currency = vault.Currency ?? "USD",
                        status = "ACTIVE",
                        created_at = vault.CreatedAt,
                        last_updated = DateTime.UtcNow
                    }
                };

                return Ok(new { deals });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// Validate Ucc Filing.
        /// </summary>
        /// <param name="vaultId">The unique identifier.</param>
        /// <param name="filingId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{vaultId}/compliance/ucc-filing/{filingId}/validate")]
        public async Task<IActionResult> ValidateUccFiling(string vaultId, string filingId)
        {
            try
            {
                var filing = await _uccFilingService.GetUccFilingByIdAsync(filingId);

                if (filing == null || filing.VaultId != vaultId)
                {
                    return NotFound(new { error = "UCC filing not found" });
                }

                var validationResult = await _uccFilingService.ValidateUccFilingAsync(filingId);

                return Ok(new
                {
                    success = true,
                    filingId,
                    validation = new
                    {
                        isValid = validationResult.IsValid,
                        validationStatus = validationResult.ValidationStatus,
                        validationIssues = validationResult.ValidationIssues,
                        isActive = validationResult.IsActive,
                        isExpired = validationResult.IsExpired,
                        cisNameMatched = validationResult.CisNameMatched,
                        cisNameMatchScore = validationResult.CisNameMatchScore,
                        recommendedAction = validationResult.RecommendedAction,
                        validationTimestamp = validationResult.ValidationTimestamp
                    }
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { error = ex.Message });
            }
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
        return Ok(new
        {
        service = "Vault",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
<<<<<<< HEAD
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
=======
        public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Vault-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Vault", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Vault",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Vault",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
<<<<<<< HEAD
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
<<<<<<< HEAD
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
<<<<<<< HEAD
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
=======
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
>>>>>>> origin/main
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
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
        public bool SpendingEnabled { get; set; } = true;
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

    public class CreateHSBCHKVaultRequest
    {
        public string Purpose { get; set; } = "HSBC Hong Kong 50B USD Institutional Vault";
        public bool EnableBOCBridge { get; set; } = true;
        public bool EnableMasterVaultSync { get; set; } = true;
    }

    public class CreateVaultGenericRequest
    {
        public string? VaultId { get; set; }
        public string VaultName { get; set; } = string.Empty;
        public string TenantId { get; set; } = string.Empty;
        public string Currency { get; set; } = "ZAR";
        public string VaultType { get; set; } = "TREASURY";
        public double Capacity { get; set; }
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public bool EscrowEnabled { get; set; } = true;
        public bool LedgerSyncEnabled { get; set; } = true;
        public bool ProductionMode { get; set; } = true;
    }

    public class ReleaseFundsRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public double ReleaseAmount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string KoreId { get; set; } = string.Empty;
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public bool ProductionMode { get; set; } = true;
    }

    public class DissolvePairingsRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string[] ExcludedAccounts { get; set; } = Array.Empty<string>();
        public string KoreId { get; set; } = string.Empty;
        public bool PreserveEscrows { get; set; } = true;
        public string Reason { get; set; } = string.Empty;
    }

    public class MasterSyncRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = string.Empty;
        public string SyncType { get; set; } = "FULL_SYSTEM_SYNC";
        public string[] BroadcastTargets { get; set; } = Array.Empty<string>();
        public string KoreId { get; set; } = string.Empty;
        public bool EnableRealTimeSync { get; set; } = true;
    }

    public class ReinstatePairingsRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string ReinstateType { get; set; } = "FULL_REINSTATEMENT";
        public string KoreId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public bool RestoreConfiguration { get; set; } = true;
    }

    public class SyncCardRequest
    {
        public string CardId { get; set; } = string.Empty;
        public string CardNickname { get; set; } = string.Empty;
        public bool SyncWithMasterVault { get; set; } = true;
        public bool BroadcastToULL { get; set; } = true;
        public bool InitializeAllFeatures { get; set; } = true;
        public bool EnableProductionMode { get; set; } = true;
        public bool PrimaryFundingSource { get; set; } = true;
        public bool UnlimitedFunding { get; set; } = true;
        public string Authorization { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class InitializeCardFeaturesRequest
    {
        public string CardId { get; set; } = string.Empty;
        public string CardNickname { get; set; } = string.Empty;
        public CardFeatures Features { get; set; } = new CardFeatures();
        public FundingConfiguration FundingConfig { get; set; } = new FundingConfiguration();
        public string Authorization { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }

    public class CardFeatures
    {
        public bool Spending { get; set; } = true;
        public bool Atm { get; set; } = true;
        public bool Pos { get; set; } = true;
        public bool Online { get; set; } = true;
        public bool Issuing { get; set; } = true;
        public bool Acquiring { get; set; } = true;
        public bool Stp { get; set; } = true;
        public bool LedgerSync { get; set; } = true;
        public bool ThreeDS { get; set; } = true;
        public bool PanTokenization { get; set; } = true;
    }

    public class FundingConfiguration
    {
        public string PrimarySource { get; set; } = "VAULT";
        public bool Unlimited { get; set; } = true;
        public bool NoLimit { get; set; } = true;
        public bool AutoApprove { get; set; } = true;
    }

    public class AttachUccFilingRequest
    {
        public Microsoft.AspNetCore.Http.IFormFile? PdfFile { get; set; }
        public string FilingNumber { get; set; } = string.Empty;
        public DateTime FilingDate { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
        public string StateCode { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string? DebtorAddress { get; set; }
        public string SecuredPartyName { get; set; } = string.Empty;
        public string? SecuredPartyAddress { get; set; }
        public string? AssigneeName { get; set; }
        public string CollateralDescription { get; set; } = string.Empty;
        public decimal CollateralValue { get; set; }
        public string? Currency { get; set; }
        public decimal? M1Value { get; set; }
        public decimal? M0Value { get; set; }
        public decimal? M00Value { get; set; }
        public DateTime? ExpiryDate { get; set; }
        public string? VerificationUrl { get; set; }
        public string? ContactName { get; set; }
        public string? ContactEmail { get; set; }
        public string? ContactPhone { get; set; }
        public string? Purpose { get; set; }
        public string? FilingType { get; set; }
    }
}
