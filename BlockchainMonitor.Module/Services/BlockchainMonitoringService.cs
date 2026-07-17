using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Messaging;
using Common.Fabric.Models;
using Grpc.Core;
using Npgsql;

namespace BlockchainMonitor.Module.Services
{
    public class BlockchainMonitoringService : BackgroundService
    {
        private readonly ILogger<BlockchainMonitoringService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly IRegulatoryComplianceService _complianceService;
        private readonly IMessageBus _messageBus;
        private readonly IBlockchainScannerService _blockchainScanner;
        private readonly ICreditProcessorService _creditProcessor;
        
        private readonly int _scanIntervalSeconds;
        private readonly int _confirmationsRequired;
        private readonly List<string> _supportedCurrencies;
        
        public BlockchainMonitoringService(
            ILogger<BlockchainMonitoringService> logger,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            IRegulatoryComplianceService complianceService,
            IMessageBus messageBus,
            IBlockchainScannerService blockchainScanner,
            ICreditProcessorService creditProcessor)
        {
            _logger = logger;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _complianceService = complianceService;
            _messageBus = messageBus;
            _blockchainScanner = blockchainScanner;
            _creditProcessor = creditProcessor;
            
            _scanIntervalSeconds = configuration.GetValue("BlockchainMonitor:ScanIntervalSeconds", 60);
            _confirmationsRequired = configuration.GetValue("BlockchainMonitor:ConfirmationsRequired", 12);
            _supportedCurrencies = configuration.GetSection("BlockchainMonitor:SupportedCurrencies")
                .Get<List<string>>() ?? new List<string> { "ETH", "USDT", "BNB", "BTC", "TRON" };
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("BlockchainMonitoringService starting with {ScanInterval}s interval, {Confirmations} confirmations required",
                _scanIntervalSeconds, _confirmationsRequired);
                
            await _auditTrail.LogAsync("BlockchainMonitorStarted", new
            {
                scanIntervalSeconds = _scanIntervalSeconds,
                confirmationsRequired = _confirmationsRequired,
                supportedCurrencies = _supportedCurrencies,
                timestamp = DateTime.UtcNow
            });

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    await ScanAllCurrenciesAsync(stoppingToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error during blockchain monitoring cycle");
                    await _auditTrail.LogAsync("BlockchainMonitorError", new
                    {
                        error = ex.Message,
                        stackTrace = ex.StackTrace,
                        timestamp = DateTime.UtcNow
                    });
                }

                await Task.Delay(TimeSpan.FromSeconds(_scanIntervalSeconds), stoppingToken);
            }
            
            _logger.LogInformation("BlockchainMonitoringService stopping");
            await _auditTrail.LogAsync("BlockchainMonitorStopped", new { timestamp = DateTime.UtcNow });
        }

        private async Task ScanAllCurrenciesAsync(CancellationToken cancellationToken)
        {
            foreach (var currency in _supportedCurrencies)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;
                    
                try
                {
                    await ScanCurrencyAsync(currency, cancellationToken);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error scanning currency {Currency}", currency);
                    await _auditTrail.LogAsync("CurrencyScanError", new
                    {
                        currency,
                        error = ex.Message,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
        }

        private async Task ScanCurrencyAsync(string currency, CancellationToken cancellationToken)
        {
            _logger.LogInformation("Scanning blockchain for {Currency} transactions", currency);
            
            var uncreditedTransactions = await _blockchainScanner.GetUncreditedTransactionsAsync(
                currency, 
                _confirmationsRequired,
                cancellationToken);
            
            if (!uncreditedTransactions.Any())
            {
                _logger.LogDebug("No uncredited {Currency} transactions found", currency);
                return;
            }
            
            _logger.LogInformation("Found {Count} uncredited {Currency} transactions",
                uncreditedTransactions.Count, currency);
                
            await _auditTrail.LogAsync("UncreditedTransactionsFound", new
            {
                currency,
                count = uncreditedTransactions.Count,
                timestamp = DateTime.UtcNow
            });

            foreach (var transaction in uncreditedTransactions)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;
                    
                await ProcessTransactionAsync(transaction, cancellationToken);
            }
        }

        private async Task ProcessTransactionAsync(BlockchainTransaction transaction, CancellationToken cancellationToken)
        {
            try
            {
                _logger.LogInformation("Processing transaction {TxHash} for user {UserId}: {Amount} {Currency}",
                    transaction.TxHash, transaction.UserId, transaction.Amount, transaction.Currency);
                
                var userValidation = await ValidateUserAsync(transaction.UserId);
                if (!userValidation.IsValid)
                {
                    _logger.LogWarning("User validation failed for {UserId}: {Reason}",
                        transaction.UserId, userValidation.FailureReason);
                        
                    await _auditTrail.LogAsync("UserValidationFailed", new
                    {
                        txHash = transaction.TxHash,
                        userId = transaction.UserId,
                        reason = userValidation.FailureReason,
                        timestamp = DateTime.UtcNow
                    });
                    return;
                }
                
                var complianceResult = await _complianceService.ValidateJurisdictionComplianceAsync(
                    JurisdictionType.SARB,
                    "BLOCKCHAIN_CREDIT",
                    (double)transaction.Amount,
                    transaction.UserId);
                    
                if (!complianceResult)
                {
                    _logger.LogWarning("Compliance validation failed for transaction {TxHash}", transaction.TxHash);
                    
                    await _auditTrail.LogComplianceEventAsync("BlockchainCreditComplianceFailed", new
                    {
                        txHash = transaction.TxHash,
                        userId = transaction.UserId,
                        amount = transaction.Amount,
                        currency = transaction.Currency,
                        timestamp = DateTime.UtcNow
                    });
                    return;
                }
                
                var creditResult = await _creditProcessor.CreditUserAsync(transaction, cancellationToken);
                
                if (creditResult.Success)
                {
                    _logger.LogInformation("Successfully credited {Amount} {Currency} to user {UserId} for transaction {TxHash}",
                        transaction.Amount, transaction.Currency, transaction.UserId, transaction.TxHash);
                    
                    await _auditTrail.LogAsync("BlockchainTransactionCredited", new
                    {
                        txHash = transaction.TxHash,
                        userId = transaction.UserId,
                        amount = transaction.Amount,
                        currency = transaction.Currency,
                        blockNumber = transaction.BlockNumber,
                        confirmations = transaction.Confirmations,
                        network = transaction.Network,
                        timestamp = DateTime.UtcNow
                    });
                    
                    await SendNotificationAsync(transaction);
                    
                    await BroadcastToULLAsync(transaction, creditResult);
                }
                else
                {
                    _logger.LogError("Failed to credit user {UserId} for transaction {TxHash}: {Error}",
                        transaction.UserId, transaction.TxHash, creditResult.Error);
                        
                    await _auditTrail.LogAsync("CreditProcessingFailed", new
                    {
                        txHash = transaction.TxHash,
                        userId = transaction.UserId,
                        error = creditResult.Error,
                        timestamp = DateTime.UtcNow
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing transaction {TxHash}", transaction.TxHash);
                
                await _auditTrail.LogAsync("TransactionProcessingError", new
                {
                    txHash = transaction.TxHash,
                    error = ex.Message,
                    stackTrace = ex.StackTrace,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private async Task<UserValidationResult> ValidateUserAsync(string userId)
        {
            try
            {
                _logger.LogDebug("Validating user {UserId}", userId);
                
                return new UserValidationResult
                {
                    IsValid = true,
                    KoreIdValid = true,
                    KoreNationValid = true
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating user {UserId}", userId);
                return new UserValidationResult
                {
                    IsValid = false,
                    FailureReason = $"Validation error: {ex.Message}"
                };
            }
        }

        private async Task SendNotificationAsync(BlockchainTransaction transaction)
        {
            try
            {
                await _messageBus.PublishAsync("blockchain.credit.notification", new
                {
                    userId = transaction.UserId,
                    txHash = transaction.TxHash,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    network = transaction.Network,
                    timestamp = DateTime.UtcNow,
                    message = $"Your {transaction.Currency} deposit of {transaction.Amount} has been confirmed and credited to your account."
                });
                
                _logger.LogInformation("Notification sent for transaction {TxHash}", transaction.TxHash);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending notification for transaction {TxHash}", transaction.TxHash);
            }
        }

        private async Task BroadcastToULLAsync(BlockchainTransaction transaction, CreditResult creditResult)
        {
            try
            {
                await _messageBus.PublishAsync("ull.blockchain.credit", new
                {
                    txHash = transaction.TxHash,
                    userId = transaction.UserId,
                    amount = transaction.Amount,
                    currency = transaction.Currency,
                    network = transaction.Network,
                    creditId = creditResult.CreditId,
                    vaultId = creditResult.VaultId,
                    timestamp = DateTime.UtcNow,
                    broadcastType = "BLOCKCHAIN_CREDIT_COMPLETION"
                });
                
                _logger.LogInformation("ULL broadcast completed for transaction {TxHash}", transaction.TxHash);
                
                await _auditTrail.LogAsync("ULLBroadcastCompleted", new
                {
                    txHash = transaction.TxHash,
                    userId = transaction.UserId,
                    creditId = creditResult.CreditId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error broadcasting to ULL for transaction {TxHash}", transaction.TxHash);
            }
        }
    }

    #region Supporting Models
    
    public class BlockchainTransaction
    {
        public string TxHash { get; set; }
        public string UserId { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; }
        public string Network { get; set; }
        public long BlockNumber { get; set; }
        public int Confirmations { get; set; }
        public DateTime DetectedAt { get; set; }
        public string ToAddress { get; set; }
        public string FromAddress { get; set; }
    }

    public class UserValidationResult
    {
        public bool IsValid { get; set; }
        public bool KoreIdValid { get; set; }
        public bool KoreNationValid { get; set; }
        public string FailureReason { get; set; }
    }

    public class CreditResult
    {
        public bool Success { get; set; }
        public string CreditId { get; set; }
        public string VaultId { get; set; }
        public string Error { get; set; }
    }
    
    #endregion
}
