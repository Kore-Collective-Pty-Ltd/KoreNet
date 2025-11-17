using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
// using KoreGuard.Module.Services; // Temporarily disabled for card pairing deployment
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardAuthorizationService : ICardAuthorizationService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardAuthorizationService> _logger;
        // private readonly IAiFraudDetectionService _fraudDetection; // Temporarily disabled for card pairing deployment

        public CardAuthorizationService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardAuthorizationService> logger)
            // IAiFraudDetectionService fraudDetection) // Temporarily disabled for card pairing deployment
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            // _fraudDetection = fraudDetection; // Temporarily disabled for card pairing deployment
        }

        public async Task<AuthorizationResponse> AuthorizeTransactionAsync(AuthorizationRequest request)
        {
            try
            {
                var transactionKoreId = _koreIdService.GenerateTransactionKoreId();
                var panHash = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(request.Pan));
                var panHashString = Convert.ToBase64String(panHash);

                _logger.LogInformation("Authorizing transaction {TransactionKoreId} for amount {Amount} {Currency}",
                    transactionKoreId, request.Amount, request.Currency);

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.CardNumberHash == panHashString);

                if (cardRecord == null)
                {
                    return new AuthorizationResponse
                    {
                        Success = false,
                        TransactionKoreId = transactionKoreId,
                        ResponseCode = "14",
                        Message = "Invalid card number",
                        Metadata = new Dictionary<string, object> { ["reason"] = "card_not_found" }
                    };
                }

                if (!cardRecord.IsActive || cardRecord.IsLocked)
                {
                    return new AuthorizationResponse
                    {
                        Success = false,
                        TransactionKoreId = transactionKoreId,
                        ResponseCode = "57",
                        Message = "Card not active or locked",
                        Metadata = new Dictionary<string, object> { ["reason"] = "card_inactive" }
                    };
                }

                if (cardRecord.AvailableBalance < (double)request.Amount)
                {
                    return new AuthorizationResponse
                    {
                        Success = false,
                        TransactionKoreId = transactionKoreId,
                        ResponseCode = "51",
                        Message = "Insufficient funds",
                        RemainingBalance = (decimal)cardRecord.AvailableBalance,
                        Metadata = new Dictionary<string, object> { ["reason"] = "insufficient_funds" }
                    };
                }

                if (cardRecord.PerTransactionLimit.HasValue && request.Amount > (decimal)cardRecord.PerTransactionLimit.Value)
                {
                    return new AuthorizationResponse
                    {
                        Success = false,
                        TransactionKoreId = transactionKoreId,
                        ResponseCode = "61",
                        Message = "Transaction exceeds limit",
                        Metadata = new Dictionary<string, object> { ["reason"] = "exceeds_limit" }
                    };
                }

                var requiresAck = Environment.GetEnvironmentVariable("KORENET_DEMO_ACK") == "yes";
                
                double fraudScore;
                string riskLevel;
                
                if (!requiresAck)
                {
                    _logger.LogError("Card authorization requires fraud detection service which is currently unavailable. Set KORENET_DEMO_ACK=yes to proceed with simulation mode (fraudScore=0.0, riskLevel=low).");
                    return new AuthorizationResponse
                    {
                        Success = false,
                        TransactionKoreId = transactionKoreId,
                        ResponseCode = "96",
                        Message = "System malfunction - fraud detection unavailable",
                        Metadata = new Dictionary<string, object>
                        {
                            ["reason"] = "fraud_detection_unavailable",
                            ["requiresAcknowledgement"] = "Set KORENET_DEMO_ACK=yes to proceed with simulation mode"
                        }
                    };
                }
                
                fraudScore = 0.0;
                riskLevel = "low";
                _logger.LogWarning("⚠️ SIMULATION MODE - Card authorization proceeding without fraud detection for transaction {TransactionKoreId}", transactionKoreId);

                cardRecord.AvailableBalance -= (double)request.Amount;
                cardRecord.PendingBalance += (double)request.Amount;
                cardRecord.LastModified = DateTime.UtcNow;
                // cardRecord.LastTransactionDate = DateTime.UtcNow; // Property removed from schema

                var transaction = new Fabric.Data.Data.Models.CardTransaction
                {
                    Id = transactionKoreId,
                    CardId = cardRecord.Id,
                    VaultId = cardRecord.VaultId,
                    TransactionType = "AUTHORIZATION",
                    Amount = (double)request.Amount,
                    Currency = request.Currency,
                    MerchantName = request.MerchantId,
                    MerchantCategory = request.MerchantCategoryCode,
                    TransactionStatus = "APPROVED",
                    CreatedAt = DateTime.UtcNow,
                    AuditTrail = $"Authorization approved for {request.Amount} {request.Currency}"
                };

                _dbContext.CardTransactions.Add(transaction);
                await _dbContext.SaveChangesAsync();

                var approvalCode = GenerateApprovalCode();

                await _auditTrail.LogAsync("TransactionAuthorized", new
                {
                    transactionKoreId,
                    cardId = cardRecord.Id,
                    amount = request.Amount,
                    currency = request.Currency,
                    merchantId = request.MerchantId,
                    approvalCode,
                    fraudScore
                });

                return new AuthorizationResponse
                {
                    Success = true,
                    TransactionKoreId = transactionKoreId,
                    ApprovalCode = approvalCode,
                    ResponseCode = "00",
                    RemainingBalance = (decimal)cardRecord.AvailableBalance,
                    Message = "Approved",
                    Metadata = new Dictionary<string, object>
                    {
                        ["fraudScore"] = fraudScore,
                        ["riskLevel"] = riskLevel
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authorizing transaction: {Message}", ex.Message);
                await _auditTrail.LogAsync("TransactionAuthorizationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> CaptureAuthorizationAsync(string authId, CaptureAuthorizationRequest request)
        {
            try
            {
                var transaction = await _dbContext.CardTransactions
                    .FirstOrDefaultAsync(t => t.Id == authId);

                if (transaction == null)
                    throw new KeyNotFoundException($"Authorization {authId} not found");

                _logger.LogInformation("Capturing authorization {AuthId} for final amount {FinalAmount}",
                    authId, request.FinalAmount);

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == transaction.CardId);

                if (cardRecord != null)
                {
                    var amountDifference = (double)request.FinalAmount - transaction.Amount;
                    cardRecord.PendingBalance -= transaction.Amount;
                    cardRecord.Balance -= (double)request.FinalAmount;

                    if (amountDifference != 0)
                    {
                        cardRecord.AvailableBalance += Math.Abs(amountDifference) * (amountDifference < 0 ? 1 : -1);
                    }
                }

                transaction.Amount = (double)request.FinalAmount;
                transaction.TransactionStatus = "CAPTURED";
                transaction.SettledAt = DateTime.UtcNow;

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("AuthorizationCaptured", new
                {
                    authId,
                    finalAmount = request.FinalAmount,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["authId"] = authId,
                    ["status"] = "captured",
                    ["finalAmount"] = request.FinalAmount,
                    ["capturedAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error capturing authorization {AuthId}: {Message}", authId, ex.Message);
                await _auditTrail.LogAsync("AuthorizationCaptureError", new { error = ex.Message, authId, request });
                throw;
            }
        }

        public async Task ReverseAuthorizationAsync(string authId)
        {
            try
            {
                var transaction = await _dbContext.CardTransactions
                    .FirstOrDefaultAsync(t => t.Id == authId);

                if (transaction == null)
                    throw new KeyNotFoundException($"Authorization {authId} not found");

                _logger.LogInformation("Reversing authorization {AuthId}", authId);

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == transaction.CardId);

                if (cardRecord != null)
                {
                    cardRecord.AvailableBalance += transaction.Amount;
                    cardRecord.PendingBalance -= transaction.Amount;
                }

                transaction.TransactionStatus = "REVERSED";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("AuthorizationReversed", new
                {
                    authId,
                    amount = transaction.Amount,
                    reversedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reversing authorization {AuthId}: {Message}", authId, ex.Message);
                await _auditTrail.LogAsync("AuthorizationReversalError", new { error = ex.Message, authId });
                throw;
            }
        }

        private string GenerateApprovalCode()
        {
            var random = new Random();
            return random.Next(100000, 999999).ToString();
        }
    }
}
