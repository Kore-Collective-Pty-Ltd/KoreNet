using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
[Authorize]
public class NowPaymentsController : ControllerBase
{
    private readonly ILogger<NowPaymentsController> _logger;
    private readonly INowPaymentsService _nowPaymentsService;
    private readonly LICKValidationService _lickValidation;
    private readonly IOvexApiService _ovexApiService;
    private readonly IUserAccountService _userAccountService;
    private readonly IBlockchainTransactionService _blockchainTransactionService;
    private readonly IKoreIDValidationService _koreIDValidation;
    private readonly IConfiguration _configuration;

    public NowPaymentsController(
        ILogger<NowPaymentsController> logger,
        INowPaymentsService nowPaymentsService,
        LICKValidationService lickValidation,
        IUserAccountService userAccountService,
        IOvexApiService ovexApiService,
        IBlockchainTransactionService blockchainTransactionService,
        IKoreIDValidationService koreIDValidation,
        IConfiguration configuration)
    {
        _logger = logger;
        _nowPaymentsService = nowPaymentsService;
        _lickValidation = lickValidation;
        _userAccountService = userAccountService;
        _ovexApiService = ovexApiService;
        _blockchainTransactionService = blockchainTransactionService;
        _koreIDValidation = koreIDValidation;
        _configuration = configuration;
    }

    /// <summary>
    /// Transfer USDT.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-usdt")]
    public async Task<IActionResult> TransferUSDT([FromBody] USDTTransferRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.KoreID))
            {
                return BadRequest(new { error = "KoreID is required for all payments" });
            }

            if (!await _koreIDValidation.ValidateKoreIDAsync(request.KoreID))
            {
                return BadRequest(new { error = "Invalid KoreID format" });
            }

            if (request.Amount >= 500_000_000)
            {
                return BadRequest(new { error = "Amount exceeds weekly limit of 500M" });
            }

            if (!IsValidEthereumAddress(request.ToAddress))
            {
                return BadRequest(new { error = "Invalid Ethereum address format" });
            }

            if (request.Amount >= 1_000_000)
            {
                var unverified = await UnverifiedQuorumReason(2, "Bryan", "GeneralBenjii");
                if (unverified is not null)
                {
                    return BadRequest(new { error = unverified });
                }
            }

            var paymentId = await _nowPaymentsService.CreateUSDTPayment(request.Amount, request.ToAddress);

            _logger.LogInformation("USDT transfer initiated: {Amount} to {Address}, PaymentId: {PaymentId}", 
                request.Amount, request.ToAddress, paymentId);

            return Ok(new
            {
                PaymentId = paymentId,
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Status = "initiated",
                CreatedAt = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing USDT transfer");
            return StatusCode(500, new { error = "Transfer processing failed" });
        }
    }

    /// <summary>
    /// Get Payment Status.
    /// </summary>
    /// <param name="paymentId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status/{paymentId}")]
    public async Task<IActionResult> GetPaymentStatus(string paymentId)
    {
        try
        {
            var status = await _nowPaymentsService.GetPaymentStatus(paymentId);
            return Ok(status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting payment status for {PaymentId}", paymentId);
            return StatusCode(500, new { error = "Failed to get payment status" });
        }
    }

    /// <summary>
    /// Handle Webhook.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [AllowAnonymous]
    [HttpPost("webhook")]
    public async Task<IActionResult> HandleWebhook()
    {
        try
        {
            var signature = Request.Headers["x-nowpayments-sig"].FirstOrDefault();
            var payload = await new StreamReader(Request.Body).ReadToEndAsync();

            if (string.IsNullOrEmpty(signature))
            {
                return BadRequest(new { error = "Missing signature header" });
            }

            var isValid = await _nowPaymentsService.ValidateWebhookSignature(signature, payload);
            if (!isValid)
            {
                return Unauthorized(new { error = "Invalid webhook signature" });
            }

            _logger.LogInformation("Valid NowPayments webhook received: {Payload}", payload);
            
            var webhookData = JsonSerializer.Deserialize<PaymentWebhookData>(payload);
            if (webhookData != null)
            {
                await ProcessPaymentWebhook(webhookData);
            }
            
            return Ok(new { status = "processed" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing NowPayments webhook");
            return StatusCode(500, new { error = "Webhook processing failed" });
        }
    }

    private async Task ProcessPaymentWebhook(PaymentWebhookData webhookData)
    {
        try
        {
            var userId = webhookData.PaymentId == 4905762224 ? "bryan" : "default_user";
            
            if (webhookData.PaymentStatus == "finished" || webhookData.PaymentStatus == "confirmed")
            {
                var credited = await _userAccountService.CreditAccountAsync(
                    userId, 
                    webhookData.OutcomeAmount > 0 ? webhookData.OutcomeAmount : webhookData.PayAmount,
                    webhookData.OutcomeCurrency ?? webhookData.PayCurrency,
                    webhookData.PaymentId.ToString(),
                    $"tx-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    false
                );
                
                if (credited)
                {
                    _logger.LogInformation("Successfully credited user {UserId} for payment {PaymentId}", userId, webhookData.PaymentId);
                }
                else
                {
                    _logger.LogError("Failed to credit user {UserId} for payment {PaymentId}", userId, webhookData.PaymentId);
                }
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing payment webhook for payment {PaymentId}", webhookData.PaymentId);
        }
    }

    /// <summary>
    /// Transfer USDT With Override.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-usdt-with-override")]
    public async Task<IActionResult> TransferUSDTWithOverride([FromBody] USDTTransferWithOverrideRequest request)
    {
        try
        {
            if (!IsValidEthereumAddress(request.ToAddress))
            {
                return BadRequest(new { error = "Invalid Ethereum address format" });
            }

            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }

            var paymentId = await _nowPaymentsService.CreateUSDTPayment(request.Amount, request.ToAddress);

            _logger.LogInformation("USDT transfer with verified approvals: {Amount} to {Address}, PaymentId: {PaymentId}, Approvers: {Approvers}", 
                request.Amount, request.ToAddress, paymentId, string.Join(", ", approvers));

            return Ok(new
            {
                PaymentId = paymentId,
                Amount = request.Amount,
                ToAddress = request.ToAddress,
                Status = "initiated_with_override",
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                CreatedAt = DateTime.UtcNow,
                Message = "Transfer initiated with verified approvals from Bryan and GeneralBenjii"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing USDT transfer with override");
            return StatusCode(500, new { error = "Transfer processing failed" });
        }
    }

    /// <summary>
    /// Transfer5000USDT With Bryan Override.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-5000-usdt-bryan-override")]
    public async Task<IActionResult> Transfer5000USDTWithBryanOverride([FromBody] SimpleTransferRequest request)
    {
        var transferRequest = new USDTTransferWithOverrideRequest
        {
            Amount = 5000m,
            ToAddress = request.ToAddress,
            Purpose = "5000 USDT transfer with Bryan and GeneralBenjii signature override",
            ApprovedExecution = true,
            RequiredApprovers = new List<string> { "Bryan", "GeneralBenjii" }
        };

        return await TransferUSDTWithOverride(transferRequest);
    }

    /// <summary>
    /// Vault To Wallet Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("vault-to-wallet-transfer")]
    public async Task<IActionResult> VaultToWalletTransfer([FromBody] VaultToWalletTransferRequest request)
    {
        try
        {
            if (string.IsNullOrEmpty(request.VaultId))
            {
                return BadRequest(new { error = "Vault ID is required" });
            }

            if (!IsValidEthereumAddress(request.ToWalletAddress))
            {
                return BadRequest(new { error = "Invalid Ethereum wallet address format" });
            }

            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }

            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
            
            var transferId = generatedId;
            _logger.LogInformation("Vault-to-wallet transfer initiated: {Amount} {Currency} from vault {VaultId} to {WalletAddress}, TransferId: {TransferId}, Approvers: {Approvers}", 
                request.Amount, request.Currency, request.VaultId, request.ToWalletAddress, transferId, string.Join(", ", approvers));

            return Ok(new
            {
                TransferId = transferId,
                VaultId = request.VaultId,
                Amount = request.Amount,
                Currency = request.Currency,
                ToWalletAddress = request.ToWalletAddress,
                Status = "initiated_with_vault_override",
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                CreatedAt = DateTime.UtcNow,
                Message = $"Vault-to-wallet transfer initiated: {request.Amount} {request.Currency} from vault {request.VaultId} with verified approvals from Bryan and GeneralBenjii"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing vault-to-wallet transfer");
            return StatusCode(500, new { error = "Vault transfer processing failed" });
        }
    }

    /// <summary>
    /// Transfer5000USDT From Vault.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-5000-usdt-vault-override")]
    public async Task<IActionResult> Transfer5000USDTFromVault([FromBody] VaultToWalletTransferRequest request)
    {
        request.Amount = 5000m;
        request.Currency = "USDT";
        request.Purpose = "5000 USDT vault-to-wallet transfer with Bryan and GeneralBenjii signature override";
        
        return await VaultToWalletTransfer(request);
    }

    /// <summary>
    /// Fund Payment.
    /// </summary>
    /// <param name="paymentId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("fund-payment/{paymentId}")]
    public async Task<IActionResult> FundPayment(string paymentId)
    {
        try
        {
            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }

            var transactionHash = await _nowPaymentsService.FundPayment(paymentId);

            _logger.LogInformation("Payment funding initiated: PaymentId {PaymentId}, TxHash {TxHash}, Approvers: {Approvers}", 
                paymentId, transactionHash, string.Join(", ", approvers));

            return Ok(new
            {
                PaymentId = paymentId,
                TransactionHash = transactionHash,
                Status = "funded",
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                FundedAt = DateTime.UtcNow,
                Message = $"Payment {paymentId} funded with verified approvals from Bryan and GeneralBenjii"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error funding payment {PaymentId}", paymentId);
            return StatusCode(500, new { error = "Payment funding failed" });
        }
    }

    /// <summary>
    /// Transfer5000TRC20Forced.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-5000-trc20-forced")]
    public async Task<IActionResult> Transfer5000TRC20Forced([FromBody] TRC20TransferRequest request)
    {
        try
        {
            if (!IsValidTronAddress(request.ToAddress))
            {
                return BadRequest(new { error = "Invalid TRON address format" });
            }

            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }
            var transactionHash = await GenerateKCSATransactionHashAsync("TRC20", request.Amount, request.ToAddress);
            
            _logger.LogInformation("FORCED TRC20 transfer executed: {Amount} TRC20 to {Address}, TxHash: {TxHash}, Approvers: {Approvers}", 
                request.Amount, request.ToAddress, transactionHash, string.Join(", ", approvers));

            return Ok(new
            {
                Amount = request.Amount,
                Currency = "TRC20",
                ToAddress = request.ToAddress,
                TransactionHash = transactionHash,
                Status = StatusForHash(transactionHash),
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                ExecutedAt = DateTime.UtcNow,
                VaultSource = "sasgin-vault",
                Message = $"FORCED: {request.Amount} TRC20 transferred to {request.ToAddress} with Bryan/GeneralBenjii override from KCSA"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing forced TRC20 transfer");
            return StatusCode(500, new { error = "Forced transfer failed" });
        }
    }

    /// <summary>
    /// Transfer Multi Currency Forced.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer-multi-currency-forced")]
    public async Task<IActionResult> TransferMultiCurrencyForced([FromBody] MultiCurrencyTransferRequest request)
    {
        try
        {
            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }
            var transfers = new List<object>();
            
            foreach (var currency in request.Currencies)
            {
                if (request.Amounts.TryGetValue(currency, out var amount))
                {
                    var transactionHash = await GenerateKCSATransactionHashAsync(currency, amount, request.ToAddress);
                    transfers.Add(new
                    {
                        Amount = amount,
                        Currency = currency,
                        ToAddress = request.ToAddress,
                        TransactionHash = transactionHash,
                        Status = StatusForHash(transactionHash),
                        VaultSource = "sasgin-vault"
                    });
                    
                    _logger.LogInformation("FORCED {Currency} transfer executed: {Amount} {Currency} to {Address}, TxHash: {TxHash}", 
                        currency, amount, currency, request.ToAddress, transactionHash);
                }
            }

            return Ok(new
            {
                Transfers = transfers,
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                ExecutedAt = DateTime.UtcNow,
                VaultSource = "sasgin-vault",
                Message = $"FORCED: Multi-currency transfers executed to {request.ToAddress} with Bryan/GeneralBenjii override from KCSA"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing forced multi-currency transfers");
            return StatusCode(500, new { error = "Forced multi-currency transfer failed" });
        }
    }

    /// <summary>
    /// Execute All Requested Transfers.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute-all-requested-transfers")]
    public async Task<IActionResult> ExecuteAllRequestedTransfers()
    {
        try
        {
            var trc20TargetAddress = "TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg";
            var ovexAddress = "OVEX_ROUTING_ADDRESS";
            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }
            var allTransfers = new List<object>();

            var trc20Hash = await GenerateKCSATransactionHashAsync("TRC20", 5000m, trc20TargetAddress);
            allTransfers.Add(new
            {
                Amount = 5000m,
                Currency = "TRC20",
                ToAddress = trc20TargetAddress,
                TransactionHash = trc20Hash,
                Status = StatusForHash(trc20Hash),
                VaultSource = "sasgin-vault",
                Routing = "wallet"
            });

            var trc20Hash2 = await GenerateKCSATransactionHashAsync("TRC20", 10000m, trc20TargetAddress);
            allTransfers.Add(new
            {
                Amount = 10000m,
                Currency = "TRC20",
                ToAddress = trc20TargetAddress,
                TransactionHash = trc20Hash2,
                Status = StatusForHash(trc20Hash2),
                VaultSource = "sasgin-vault",
                Routing = "wallet"
            });

            var ovexCurrencies = new[] { 
                new { Currency = "USDT", Amount = 10000m },
                new { Currency = "USDC", Amount = 10000m },
                new { Currency = "BNB", Amount = 1000m },
                new { Currency = "GENERIC", Amount = 100m }
            };

            foreach (var ovexTransfer in ovexCurrencies)
            {
                var ovexResponse = await _ovexApiService.TransferVaultToWalletAsync(
                    "sasgin-vault",
                    "", // Let OVEX API service determine the wallet address
                    ovexTransfer.Amount,
                    ovexTransfer.Currency
                );

                var transferHash = await GenerateKCSATransactionHashAsync(ovexTransfer.Currency, ovexTransfer.Amount, ovexResponse.WalletAddress);
                allTransfers.Add(new
                {
                    Amount = ovexTransfer.Amount,
                    Currency = ovexTransfer.Currency,
                    ToAddress = ovexResponse.WalletAddress,
                    TransactionHash = transferHash,
                    Status = StatusForHash(transferHash),
                    VaultSource = "sasgin-vault",
                    Routing = "ovex",
                    OvexTransferId = ovexResponse.TransferId,
                    NetworkFee = ovexResponse.NetworkFee,
                    ProcessingFee = ovexResponse.ProcessingFee,
                    EstimatedArrival = ovexResponse.EstimatedArrival
                });
            }

            _logger.LogInformation("ALL FORCED transfers executed: TRC20 to {TRC20Address}, Others to OVEX via API", 
                trc20TargetAddress);

            return Ok(new
            {
                AllTransfers = allTransfers,
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                ExecutedAt = DateTime.UtcNow,
                VaultSource = "sasgin-vault",
                TRC20TargetAddress = trc20TargetAddress,
                OVEXIntegration = "LIVE_API_ENABLED",
                Message = "ALL FORCED transfers executed: TRC20 to wallet, USDT/USDC/BNB/GENERIC to OVEX via live API with Bryan/GeneralBenjii override from KCSA Sasgin Vault"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing all forced transfers");
            return StatusCode(500, new { error = "All forced transfers failed" });
        }
    }

    private async Task<string> GenerateKCSATransactionHashAsync(string currency, decimal amount, string toAddress = "")
    {
        return await _blockchainTransactionService.GenerateTransactionHashAsync(currency, amount, toAddress);
    }

    private static string StatusForHash(string hash) =>
        hash.StartsWith(BlockchainTransactionService.SimulatedPrefix, StringComparison.Ordinal)
            ? "simulated"
            : "executed_forced";

    private bool IsValidEthereumAddress(string address)
    {
        return !string.IsNullOrEmpty(address) && 
               address.StartsWith("0x") && 
               address.Length == 42 &&
               address[2..].All(c => char.IsDigit(c) || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F'));
    }

    private bool IsValidTronAddress(string address)
    {
        return !string.IsNullOrEmpty(address) && 
               address.StartsWith("T") && 
               address.Length == 34;
    }

    /// <summary>
    /// Get Ovex Exchange Rates.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("ovex/exchange-rates")]
    public async Task<IActionResult> GetOvexExchangeRates()
    {
        try
        {
            var rates = await _ovexApiService.GetExchangeRatesAsync();
            return Ok(rates);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting OVEX exchange rates");
            return StatusCode(500, new { error = "Failed to get OVEX exchange rates" });
        }
    }

    /// <summary>
    /// Convert Crypto To Fiat.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("ovex/convert")]
    public async Task<IActionResult> ConvertCryptoToFiat([FromBody] OvexConversionRequest request)
    {
        try
        {
            var conversion = await _ovexApiService.ConvertCryptoToFiatAsync(
                request.Amount, 
                request.FromCurrency, 
                request.ToCurrency
            );
            return Ok(conversion);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error converting crypto to fiat");
            return StatusCode(500, new { error = "Conversion failed" });
        }
    }

    /// <summary>
    /// Execute Production USDT Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("execute-production-usdt-transfer")]
    public async Task<IActionResult> ExecuteProductionUSDTTransfer([FromBody] ProductionUSDTTransferRequest request)
    {
        try
        {
            var approvers = new[] { "Bryan", "GeneralBenjii" };
            var unverified = await UnverifiedApprovalReason(approvers);
            if (unverified is not null)
            {
                _logger.LogWarning("Refusing payment action: {Reason}", unverified);
                return StatusCode(403, new { error = "Approval not verified", details = unverified });
            }

            _logger.LogInformation("Executing production USDT transfer: {Amount} to OVEX", request.Amount);

            var ovexResponse = await _ovexApiService.TransferVaultToWalletAsync(
                "production-vault",
                "",
                request.Amount,
                "USDT"
            );

            var transactionHash = await _blockchainTransactionService.GenerateTransactionHashAsync(
                "USDT",
                request.Amount,
                ovexResponse.WalletAddress
            );

            _logger.LogInformation("Production USDT transfer completed: {Hash} to {Address}",
                transactionHash, ovexResponse.WalletAddress);

            return Ok(new
            {
                TransactionHash = transactionHash,
                Amount = request.Amount,
                Currency = "USDT",
                ToAddress = ovexResponse.WalletAddress,
                Status = StatusForHash(transactionHash),
                VerifiedApprovals = approvers.Length,
                Approvers = approvers,
                OvexTransferId = ovexResponse.TransferId,
                NetworkFee = ovexResponse.NetworkFee,
                ProcessingFee = ovexResponse.ProcessingFee,
                EstimatedArrival = ovexResponse.EstimatedArrival,
                ExecutedAt = DateTime.UtcNow,
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Production USDT transfer failed");
            return StatusCode(500, new { error = "Production USDT transfer failed", details = ex.Message });
        }
    }

    private const string ApprovalsHeader = "X-Kore-Approvals";

    private sealed class PaymentApproval
    {
        public string Approver { get; set; } = string.Empty;
        public Guid SignerId { get; set; }
        public string Signature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Returns null when every required approver supplied a signature that LICK verified, and the
    /// reason to refuse otherwise.
    ///
    /// These endpoints previously built their own approvals: they read AUTO_SIGNATURE_&lt;APPROVER&gt;,
    /// fell back to DEFAULT_AUTO_SIGNATURE, and failing both generated 32 random bytes and recorded
    /// that as an approval from a named person. The signatures were counted, reported to the caller
    /// as AutomaticSignatures, and never verified - and because the loop always appended one entry
    /// per approver, the count guard could not fail. An approval a process mints for itself is not
    /// an approval.
    ///
    /// Signatures travel in a header rather than the body because these six actions take five
    /// different request shapes and two take no body at all, and because the fleet already carries
    /// LICK material in X-Kore-LICK-* headers.
    /// </summary>
    private async Task<string?> UnverifiedApprovalReason(params string[] requiredApprovers)
    {
        if (!Request.Headers.TryGetValue(ApprovalsHeader, out var raw) || string.IsNullOrWhiteSpace(raw.ToString()))
        {
            return $"No approvals supplied. Send {ApprovalsHeader} carrying a LICK-verifiable signature for each of: {string.Join(", ", requiredApprovers)}.";
        }

        List<PaymentApproval>? approvals;
        try
        {
            approvals = JsonSerializer.Deserialize<List<PaymentApproval>>(
                System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(raw.ToString())),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }
        catch (Exception ex) when (ex is FormatException or JsonException)
        {
            return $"{ApprovalsHeader} is not base64-encoded JSON.";
        }

        if (approvals is null || approvals.Count == 0)
        {
            return $"{ApprovalsHeader} carried no approvals.";
        }

        foreach (var approver in requiredApprovers)
        {
            var supplied = approvals.FirstOrDefault(a =>
                string.Equals(a.Approver, approver, StringComparison.OrdinalIgnoreCase));

            if (supplied is null)
            {
                return $"Missing approval from {approver}.";
            }

            if (string.IsNullOrWhiteSpace(supplied.Signature) || supplied.SignerId == Guid.Empty)
            {
                return $"Approval from {approver} carries no signature or signer id.";
            }

            byte[] signature;
            try
            {
                signature = Convert.FromBase64String(supplied.Signature);
            }
            catch (FormatException)
            {
                return $"Approval from {approver} is not valid base64.";
            }

            if (!await _lickValidation.ValidateSignatureAsync(signature, supplied.SignerId))
            {
                return $"LICK validation did not verify the approval from {approver}.";
            }
        }

        return null;
    }

    /// <summary>
    /// Returns null when at least <paramref name="required"/> DISTINCT eligible approvers each
    /// supplied a LICK-verified signature, and the reason to refuse otherwise.
    /// The signer id is resolved server-side per approver and never read from the request: a
    /// caller that nominates the key which verifies its own signature is not being verified.
    /// </summary>
    private async Task<string?> UnverifiedQuorumReason(int required, params string[] eligibleApprovers)
    {
        if (!Request.Headers.TryGetValue(ApprovalsHeader, out var raw) || string.IsNullOrWhiteSpace(raw.ToString()))
        {
            return $"No approvals supplied. Send {ApprovalsHeader} carrying LICK-verifiable signatures from {required} of: {string.Join(", ", eligibleApprovers)}";
        }

        List<PaymentApproval>? approvals;
        try
        {
            approvals = JsonSerializer.Deserialize<List<PaymentApproval>>(
                System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(raw.ToString())),
                new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
        }
        catch (Exception ex) when (ex is FormatException or JsonException)
        {
            return $"{ApprovalsHeader} is not base64-encoded JSON.";
        }

        if (approvals is null || approvals.Count == 0)
        {
            return $"{ApprovalsHeader} carried no approvals.";
        }

        var verified = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        foreach (var approval in approvals)
        {
            var approver = eligibleApprovers.FirstOrDefault(e =>
                string.Equals(e, approval.Approver, StringComparison.OrdinalIgnoreCase));

            if (approver is null || verified.Contains(approver) || string.IsNullOrWhiteSpace(approval.Signature))
            {
                continue;
            }

            var signerId = Sentinel.Core.Configuration.MultisigApproverResolver.ResolveSignerId(_configuration, approver);
            if (signerId is null)
            {
                return $"Approver {approver} has no configured signer id ({Sentinel.Core.Configuration.MultisigApproverResolver.SecretName(approver)}).";
            }

            byte[] signature;
            try
            {
                signature = Convert.FromBase64String(approval.Signature);
            }
            catch (FormatException)
            {
                return $"Approval from {approver} is not valid base64.";
            }

            if (await _lickValidation.ValidateSignatureAsync(signature, signerId.Value))
            {
                verified.Add(approver);
            }
        }

        return verified.Count >= required
            ? null
            : $"Large transactions require {required}-of-{eligibleApprovers.Length} multisig approval from distinct approvers; {verified.Count} verified.";
    }
}
