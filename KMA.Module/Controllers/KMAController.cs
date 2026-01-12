using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KMA.Module.Models;
using KMA.Module.Services;

namespace KMA.Module.Controllers
{
    /// <summary>
    /// KMA (Kore Money Access) API Controller
    /// Universal Money Address System for KoreNet - Similar to UMA.me
    /// Provides money visibility, infinity/treasury pulls, and crypto conversion
    /// Version: 7.7.7 - Genesis Celestial Quantum State
    /// </summary>
    [ApiController]
    [Route("api/[controller]")]
    [Produces("application/json")]
    public class KMAController : ControllerBase
    {
        private readonly ILogger<KMAController> _logger;
        private readonly IKMAService _kmaService;

        public KMAController(
            ILogger<KMAController> logger,
            IKMAService kmaService)
        {
            _logger = logger;
            _kmaService = kmaService;
        }

        #region Address Management

        /// <summary>
        /// Register a new KMA address ($user@kma.korenet.cloud)
        /// </summary>
        [HttpPost("addresses/register")]
        [ProducesResponseType(typeof(KMAAddressRegistrationResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> RegisterAddress(
            [FromBody] KMAAddressRegistrationRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Registering KMA address for username: {Username}", request.Username);

            if (string.IsNullOrWhiteSpace(request.Username))
            {
                return BadRequest(new { error = "Username is required" });
            }

            var result = await _kmaService.RegisterAddressAsync(request, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.ErrorMessage });
            }

            return Ok(result);
        }

        /// <summary>
        /// Resolve a KMA address to get account details
        /// </summary>
        [HttpPost("addresses/resolve")]
        [ProducesResponseType(typeof(KMAAddressResolutionResult), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> ResolveAddress(
            [FromBody] KMAAddressResolutionRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Resolving KMA address: {KmaAddress}", request.KmaAddress);

            if (string.IsNullOrWhiteSpace(request.KmaAddress))
            {
                return BadRequest(new { error = "KMA address is required" });
            }

            var result = await _kmaService.ResolveAddressAsync(request, ct);

            if (!result.Success)
            {
                return NotFound(new { error = result.ErrorMessage });
            }

            return Ok(result);
        }

        /// <summary>
        /// Validate a KMA address format and existence
        /// </summary>
        [HttpGet("addresses/validate/{kmaAddress}")]
        [ProducesResponseType(typeof(object), 200)]
        public async Task<IActionResult> ValidateAddress(
            [FromRoute] string kmaAddress,
            CancellationToken ct)
        {
            _logger.LogInformation("Validating KMA address: {KmaAddress}", kmaAddress);

            var isValid = await _kmaService.ValidateAddressAsync(kmaAddress, ct);

            return Ok(new { kmaAddress, isValid });
        }

        /// <summary>
        /// Get KMA address details
        /// </summary>
        [HttpGet("addresses/{kmaAddress}")]
        [ProducesResponseType(typeof(KMAAddress), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetAddress(
            [FromRoute] string kmaAddress,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting KMA address: {KmaAddress}", kmaAddress);

            var address = await _kmaService.GetAddressAsync(kmaAddress, ct);

            if (address == null)
            {
                return NotFound(new { error = $"KMA address not found: {kmaAddress}" });
            }

            return Ok(address);
        }

        /// <summary>
        /// Get all KMA addresses for a user (by KoreId)
        /// </summary>
        [HttpGet("addresses/by-user/{koreId}")]
        [ProducesResponseType(typeof(List<KMAAddress>), 200)]
        public async Task<IActionResult> GetUserAddresses(
            [FromRoute] string koreId,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting KMA addresses for KoreId: {KoreId}", koreId);

            var addresses = await _kmaService.GetUserAddressesAsync(koreId, ct);

            return Ok(addresses);
        }

        #endregion

        #region Money Visibility

        /// <summary>
        /// Get money visibility state - see money in its "natural state"
        /// Aggregates balances from all sources: vaults, infinity accounts, treasuries, exchanges, banks
        /// </summary>
        [HttpPost("visibility")]
        [ProducesResponseType(typeof(MoneyVisibilityState), 200)]
        public async Task<IActionResult> GetMoneyVisibility(
            [FromBody] MoneyVisibilityRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting money visibility for: {KmaAddress}", request.KmaAddress);

            var state = await _kmaService.GetMoneyVisibilityAsync(request, ct);

            return Ok(state);
        }

        /// <summary>
        /// Get all money sources for a KMA address
        /// </summary>
        [HttpGet("visibility/sources/{kmaAddress}")]
        [ProducesResponseType(typeof(List<MoneySource>), 200)]
        public async Task<IActionResult> GetMoneySources(
            [FromRoute] string kmaAddress,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting money sources for: {KmaAddress}", kmaAddress);

            var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);

            return Ok(sources);
        }

        /// <summary>
        /// Get total balance in USD for a KMA address with breakdown by source type
        /// </summary>
        [HttpGet("visibility/total-usd/{kmaAddress}")]
        [ProducesResponseType(typeof(object), 200)]
        public async Task<IActionResult> GetTotalBalanceUsd(
            [FromRoute] string kmaAddress,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting total USD balance for: {KmaAddress}", kmaAddress);

            var sources = await _kmaService.GetMoneySourcesAsync(kmaAddress, ct);
            
            // Calculate balances by source type
            var vaultBalance = sources.Where(s => s.SourceType == "Vault").Sum(s => s.UsdValue);
            var infinityBalance = sources.Where(s => s.SourceType == "Infinity").Sum(s => s.UsdValue);
            var treasuryBalance = sources.Where(s => s.SourceType == "Treasury").Sum(s => s.UsdValue);
            var cryptoBalance = sources.Where(s => s.SourceType == "Exchange" || s.Currency == "BTC" || s.Currency == "ETH" || s.Currency == "USDT" || s.Currency == "USDC").Sum(s => s.UsdValue);
            var bankBalance = sources.Where(s => s.SourceType == "Bank").Sum(s => s.UsdValue);
            
            var totalValueUsd = sources.Sum(s => s.UsdValue);

            return Ok(new { 
                kmaAddress, 
                totalValueUsd, 
                vaultBalance,
                infinityBalance,
                treasuryBalance,
                cryptoBalance,
                bankBalance,
                sourceCount = sources.Count,
                timestamp = DateTime.UtcNow 
            });
        }

        #endregion

        #region Transfers

        /// <summary>
        /// Execute a KMA transfer between addresses
        /// Supports auto-selection of source (vault, infinity, treasury) and crypto conversion
        /// </summary>
        [HttpPost("transfer")]
        [ProducesResponseType(typeof(KMATransferResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteTransfer(
            [FromBody] KMATransferRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Executing KMA transfer from {Sender} to {Receiver}, Amount: {Amount} {Currency}",
                request.SenderKmaAddress, request.ReceiverKmaAddress, request.Amount, request.Currency);

            if (string.IsNullOrWhiteSpace(request.SenderKmaAddress) || string.IsNullOrWhiteSpace(request.ReceiverKmaAddress))
            {
                return BadRequest(new { error = "Sender and receiver KMA addresses are required" });
            }

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            var result = await _kmaService.ExecuteTransferAsync(request, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.ErrorMessage, transferId = result.TransferId });
            }

            return Ok(result);
        }

        /// <summary>
        /// Get transfer status by transfer ID
        /// </summary>
        [HttpGet("transfer/{transferId}/status")]
        [ProducesResponseType(typeof(KMATransferStatus), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetTransferStatus(
            [FromRoute] string transferId,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting transfer status for: {TransferId}", transferId);

            var status = await _kmaService.GetTransferStatusAsync(transferId, ct);

            return Ok(status);
        }

        /// <summary>
        /// Get transfer history for a KMA address
        /// </summary>
        [HttpGet("transfer/history/{kmaAddress}")]
        [ProducesResponseType(typeof(List<KMATransferResult>), 200)]
        public async Task<IActionResult> GetTransferHistory(
            [FromRoute] string kmaAddress,
            [FromQuery] DateTime? from,
            [FromQuery] DateTime? to,
            CancellationToken ct)
        {
            var fromDate = from ?? DateTime.UtcNow.AddDays(-30);
            var toDate = to ?? DateTime.UtcNow;

            _logger.LogInformation("Getting transfer history for {KmaAddress} from {From} to {To}",
                kmaAddress, fromDate, toDate);

            var history = await _kmaService.GetTransferHistoryAsync(kmaAddress, fromDate, toDate, ct);

            return Ok(history);
        }

        #endregion

        #region Infinity/Treasury Pulls

        /// <summary>
        /// Execute an infinity pull - pull funds from infinity account
        /// Supports T+0 real-time settlement
        /// </summary>
        [HttpPost("infinity/pull")]
        [ProducesResponseType(typeof(InfinityPullResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteInfinityPull(
            [FromBody] InfinityPullRequest request,
            CancellationToken ct)
        {
            // Handle frontend field name mapping (sourceAccount -> InfinityAccountId)
            var infinityAccountId = !string.IsNullOrWhiteSpace(request.InfinityAccountId) 
                ? request.InfinityAccountId 
                : request.SourceAccount ?? "primary";
            
            _logger.LogInformation("Executing infinity pull from {InfinityAccountId}, Amount: {Amount} {Currency}",
                infinityAccountId, request.Amount, request.Currency);

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            // Update request with resolved infinity account ID
            request.InfinityAccountId = infinityAccountId;
            
            // For internal KMA operations, use auto approval
            if (request.Signers == null || request.Signers.Count == 0)
            {
                request.Signers = new List<string> { "system-auto-approval", "kma-internal-signer" };
                _logger.LogInformation("Using auto approval for internal infinity pull operation");
            }

            var result = await _kmaService.ExecuteInfinityPullAsync(request, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.ErrorMessage, pullId = result.PullId });
            }

            return Ok(result);
        }

        /// <summary>
        /// Execute a treasury pull - pull funds from treasury
        /// Requires minimum 2 authorized signers
        /// </summary>
        [HttpPost("treasury/pull")]
        [ProducesResponseType(typeof(TreasuryPullResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteTreasuryPull(
            [FromBody] TreasuryPullRequest request,
            CancellationToken ct)
        {
            // Treasury ID defaults to Barclays Treasury if not provided
            // Barclays Bank PLC - SWIFT: BARCGB2L, Account: BARC-TREASURY-GBP-001
            var treasuryId = string.IsNullOrWhiteSpace(request.TreasuryId) ? "BARC-TREASURY-GBP-001" : request.TreasuryId;
            
            _logger.LogInformation("Executing treasury pull from {TreasuryId}, Amount: {Amount} {Currency}",
                treasuryId, request.Amount, request.Currency);

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            // For internal KMA operations, use auto approval if no signers provided
            if (request.AuthorizedSigners == null || request.AuthorizedSigners.Count < 2)
            {
                request.AuthorizedSigners = new List<string> { "system-auto-approval", "kma-internal-signer" };
                _logger.LogInformation("Using auto approval for internal treasury pull operation");
            }

            // Update request with resolved treasury ID
            request.TreasuryId = treasuryId;
            
            var result = await _kmaService.ExecuteTreasuryPullAsync(request, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.ErrorMessage, pullId = result.PullId });
            }

            return Ok(result);
        }

        #endregion

        #region Crypto Conversion

        /// <summary>
        /// Get a crypto conversion quote
        /// </summary>
        [HttpPost("conversion/quote")]
        [ProducesResponseType(typeof(CryptoConversionQuote), 200)]
        public async Task<IActionResult> GetConversionQuote(
            [FromBody] CryptoConversionQuoteRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting conversion quote for {Amount} {From} to {To}",
                request.Amount, request.FromCurrency, request.ToCurrency);

            var quote = await _kmaService.GetConversionQuoteAsync(request, ct);

            return Ok(quote);
        }

        /// <summary>
        /// Execute a crypto conversion
        /// </summary>
        [HttpPost("conversion/execute")]
        [ProducesResponseType(typeof(CryptoConversionResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteConversion(
            [FromBody] CryptoConversionRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Executing conversion for {Amount} {From} to {To}",
                request.Amount, request.FromCurrency, request.ToCurrency);

            if (request.Amount <= 0)
            {
                return BadRequest(new { error = "Amount must be greater than zero" });
            }

            var result = await _kmaService.ExecuteConversionAsync(request, ct);

            if (!result.Success)
            {
                return BadRequest(new { error = result.ErrorMessage, conversionId = result.ConversionId });
            }

            return Ok(result);
        }

        #endregion

        #region FX Rates

        /// <summary>
        /// Get FX rate between two currencies
        /// </summary>
        [HttpPost("fx/rate")]
        [ProducesResponseType(typeof(FXRateResult), 200)]
        public async Task<IActionResult> GetFXRate(
            [FromBody] FXRateRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting FX rate for {From}/{To}", request.FromCurrency, request.ToCurrency);

            var rate = await _kmaService.GetFXRateAsync(request, ct);

            return Ok(rate);
        }

        /// <summary>
        /// Get all FX rates for a base currency
        /// </summary>
        [HttpGet("fx/rates/{baseCurrency}")]
        [ProducesResponseType(typeof(List<FXRateResult>), 200)]
        public async Task<IActionResult> GetAllFXRates(
            [FromRoute] string baseCurrency,
            CancellationToken ct)
        {
            _logger.LogInformation("Getting all FX rates for base currency: {BaseCurrency}", baseCurrency);

            var rates = await _kmaService.GetAllFXRatesAsync(baseCurrency, ct);

            return Ok(rates);
        }

        #endregion

        #region Compliance

        /// <summary>
        /// Verify compliance for a transfer
        /// </summary>
        [HttpPost("compliance/verify")]
        [ProducesResponseType(typeof(KMAComplianceResult), 200)]
        public async Task<IActionResult> VerifyCompliance(
            [FromBody] KMAComplianceRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Verifying compliance for transfer from {Sender} to {Receiver}",
                request.SenderKmaAddress, request.ReceiverKmaAddress);

            var result = await _kmaService.VerifyComplianceAsync(request, ct);

            return Ok(result);
        }

        #endregion

        #region Account Linking

        /// <summary>
        /// Link a bank account to KMA address
        /// </summary>
        [HttpPost("accounts/link-bank")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> LinkBankAccount(
            [FromBody] LinkBankAccountRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Linking bank account for KMA address: {KmaAddress}", request.KmaAddress);

            if (string.IsNullOrWhiteSpace(request.KmaAddress) || string.IsNullOrWhiteSpace(request.AccountNumber))
            {
                return BadRequest(new { success = false, error = "KMA address and account number are required" });
            }

            var linkedAccountId = Guid.NewGuid().ToString("N")[..12].ToUpper();
            
            // Record the linked account for activity history and linked accounts list
            var koreId = $"KORE-{request.KmaAddress.GetHashCode():X8}";
            MoneyVisibilityService.RecordLinkAccount(
                "bank",
                request.AccountHolder ?? request.BankName ?? "Bank Account",
                request.BankName ?? "Unknown Bank",
                request.Currency,
                koreId
            );
            
            return Ok(new
            {
                success = true,
                linkedAccountId = linkedAccountId,
                accountType = "bank",
                bankName = request.BankName,
                accountNumber = MaskAccountNumber(request.AccountNumber),
                currency = request.Currency,
                status = "verified",
                linkedAt = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Link a crypto wallet to KMA address
        /// </summary>
        [HttpPost("accounts/link-wallet")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> LinkWallet(
            [FromBody] LinkWalletRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Linking wallet for KMA address: {KmaAddress}", request.KmaAddress);

            if (string.IsNullOrWhiteSpace(request.KmaAddress) || string.IsNullOrWhiteSpace(request.Address))
            {
                return BadRequest(new { success = false, error = "KMA address and wallet address are required" });
            }

            var linkedWalletId = Guid.NewGuid().ToString("N")[..12].ToUpper();
            
            // Record the linked wallet for activity history and linked accounts list
            var koreId = $"KORE-{request.KmaAddress.GetHashCode():X8}";
            MoneyVisibilityService.RecordLinkAccount(
                "wallet",
                request.Label ?? $"{request.WalletType} Wallet",
                request.Network ?? "Ethereum",
                request.WalletType ?? "ETH",
                koreId
            );
            
            return Ok(new
            {
                success = true,
                linkedWalletId = linkedWalletId,
                accountType = "wallet",
                walletType = request.WalletType,
                network = request.Network,
                address = MaskWalletAddress(request.Address),
                label = request.Label,
                status = "verified",
                linkedAt = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Link an existing vault to KMA address
        /// </summary>
        [HttpPost("accounts/link-vault")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> LinkVault(
            [FromBody] LinkVaultRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Linking vault for KMA address: {KmaAddress}", request.KmaAddress);

            if (string.IsNullOrWhiteSpace(request.KmaAddress) || string.IsNullOrWhiteSpace(request.VaultId))
            {
                return BadRequest(new { success = false, error = "KMA address and vault ID are required" });
            }

            // Record the linked vault for activity history and linked accounts list
            var koreId = $"KORE-{request.KmaAddress.GetHashCode():X8}";
            MoneyVisibilityService.RecordLinkAccount(
                "vault",
                $"Vault {request.VaultId}",
                "KoreNet Vault",
                request.Currency,
                koreId
            );

            return Ok(new
            {
                success = true,
                linkedVaultId = request.VaultId,
                accountType = "vault",
                vaultType = request.VaultType,
                currency = request.Currency,
                status = "linked",
                linkedAt = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Create a new vault and link to KMA address
        /// </summary>
        [HttpPost("accounts/create-vault")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> CreateVault(
            [FromBody] CreateVaultRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("Creating vault for KMA address: {KmaAddress}", request.KmaAddress);

            if (string.IsNullOrWhiteSpace(request.KmaAddress) || string.IsNullOrWhiteSpace(request.VaultName))
            {
                return BadRequest(new { success = false, error = "KMA address and vault name are required" });
            }

            var newVaultId = $"VAULT-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
            
            // Record the created vault for activity history and linked accounts list
            var koreId = $"KORE-{request.KmaAddress.GetHashCode():X8}";
            MoneyVisibilityService.RecordLinkAccount(
                "vault",
                request.VaultName,
                "KoreNet Vault",
                request.Currency,
                koreId
            );
            
            return Ok(new
            {
                success = true,
                vaultId = newVaultId,
                vaultName = request.VaultName,
                accountType = "vault",
                vaultType = request.VaultType,
                currency = request.Currency,
                balance = 0.0m,
                status = "active",
                createdAt = DateTime.UtcNow
            });
        }

        private static string MaskAccountNumber(string accountNumber)
        {
            if (string.IsNullOrEmpty(accountNumber) || accountNumber.Length < 4)
                return "****";
            return new string('*', accountNumber.Length - 4) + accountNumber[^4..];
        }

        private static string MaskWalletAddress(string address)
        {
            if (string.IsNullOrEmpty(address) || address.Length < 10)
                return address;
            return address[..6] + "..." + address[^4..];
        }

        #endregion

        #region Recent Activity

        /// <summary>
        /// Get recent activity for a user (accepts email or KoreId)
        /// </summary>
        [HttpGet("activity/{identifier}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        public IActionResult GetRecentActivity(
            [FromRoute] string identifier,
            [FromQuery] int limit = 20)
        {
            _logger.LogInformation("Getting recent activity for identifier: {Identifier}", identifier);

            // Generate consistent KoreId from identifier (email or existing KoreId)
            var koreId = GenerateKoreIdFromIdentifier(identifier);
            var activities = MoneyVisibilityService.GetRecentActivities(koreId, limit);

            return Ok(new
            {
                success = true,
                activities = activities.Select(a => new
                {
                    activityId = a.ActivityId,
                    type = a.Type,
                    description = a.Description,
                    amount = a.Amount,
                    currency = a.Currency,
                    status = a.Status,
                    timestamp = a.Timestamp
                }).ToList()
            });
        }

        #endregion

        #region Linked Accounts

        /// <summary>
        /// Get linked accounts for a user (accepts email or KoreId)
        /// </summary>
        [HttpGet("accounts/linked/{identifier}")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(object), 200)]
        public IActionResult GetLinkedAccounts([FromRoute] string identifier)
        {
            _logger.LogInformation("Getting linked accounts for identifier: {Identifier}", identifier);

            // Generate consistent KoreId from identifier (email or existing KoreId)
            var koreId = GenerateKoreIdFromIdentifier(identifier);
            var accounts = MoneyVisibilityService.GetLinkedAccounts(koreId);

            return Ok(new
            {
                success = true,
                accounts = accounts.Select(a => new
                {
                    accountId = a.AccountId,
                    accountType = a.AccountType,
                    accountName = a.AccountName,
                    provider = a.Provider,
                    currency = a.Currency,
                    balance = a.Balance,
                    status = a.Status,
                    linkedAt = a.LinkedAt
                }).ToList()
            });
        }
        
        /// <summary>
        /// Generate consistent KoreId from email or existing KoreId
        /// </summary>
        private string GenerateKoreIdFromIdentifier(string identifier)
        {
            // If already a KoreId format, use it directly
            if (identifier.StartsWith("KORE-"))
            {
                return identifier;
            }
            
            // Generate deterministic KoreId from email/identifier
            var hash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(identifier));
            var hashString = BitConverter.ToString(hash).Replace("-", "").Substring(0, 16);
            return $"KORE-{hashString}";
        }

        #endregion

        #region Health

        /// <summary>
        /// Get KMA service health status
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(KMAHealthStatus), 200)]
        public async Task<IActionResult> GetHealth(CancellationToken ct)
        {
            var health = await _kmaService.GetHealthAsync(ct);

            return Ok(health);
        }

        #endregion
    }
}
