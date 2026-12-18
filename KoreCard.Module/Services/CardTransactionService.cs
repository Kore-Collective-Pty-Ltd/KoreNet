using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardTransactionService : ICardTransactionService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardTransactionService> _logger;

        public CardTransactionService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardTransactionService> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<List<CardTransaction>> GetTransactionsAsync(string? cardId, DateTime? startDate, DateTime? endDate, int page, int pageSize)
        {
            try
            {
                var query = _dbContext.CardTransactions.AsQueryable();

                if (!string.IsNullOrEmpty(cardId))
                    query = query.Where(t => t.CardId == cardId);

                if (startDate.HasValue)
                    query = query.Where(t => t.CreatedAt >= startDate.Value);

                if (endDate.HasValue)
                    query = query.Where(t => t.CreatedAt <= endDate.Value);

                var transactions = await query
                    .OrderByDescending(t => t.CreatedAt)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .ToListAsync();

                return transactions.Select(t => new CardTransaction
                {
                    TransactionKoreId = t.Id,
                    CardKoreId = t.CardId,
                    Amount = (decimal)t.Amount,
                    Currency = t.Currency,
                    Status = ParseTransactionStatus(t.TransactionStatus),
                    MerchantName = t.MerchantName,
                    MerchantCategoryCode = t.MerchantCategory,
                    CreatedAt = t.CreatedAt,
                    SettledAt = t.SettledAt,
                    Metadata = new Dictionary<string, object>()
                }).ToList();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving transactions: {Message}", ex.Message);
                throw;
            }
        }

        public async Task<CardTransaction> GetTransactionAsync(string transactionKoreId)
        {
            try
            {
                var transaction = await _dbContext.CardTransactions
                    .FirstOrDefaultAsync(t => t.Id == transactionKoreId);

                if (transaction == null)
                    throw new KeyNotFoundException($"Transaction {transactionKoreId} not found");

                return new CardTransaction
                {
                    TransactionKoreId = transaction.Id,
                    CardKoreId = transaction.CardId,
                    Amount = (decimal)transaction.Amount,
                    Currency = transaction.Currency,
                    Status = ParseTransactionStatus(transaction.TransactionStatus),
                    MerchantName = transaction.MerchantName,
                    MerchantCategoryCode = transaction.MerchantCategory,
                    CreatedAt = transaction.CreatedAt,
                    SettledAt = transaction.SettledAt,
                    Metadata = new Dictionary<string, object>()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving transaction {TransactionKoreId}: {Message}", transactionKoreId, ex.Message);
                throw;
            }
        }

        public async Task<Dictionary<string, object>> RefundTransactionAsync(string transactionKoreId, RefundRequest request)
        {
            try
            {
                var transaction = await _dbContext.CardTransactions
                    .FirstOrDefaultAsync(t => t.Id == transactionKoreId);

                if (transaction == null)
                    throw new KeyNotFoundException($"Transaction {transactionKoreId} not found");

                _logger.LogInformation("Processing refund for transaction {TransactionKoreId} amount {Amount}",
                    transactionKoreId, request.Amount);

                var refundKoreId = _koreIdService.GenerateTransactionKoreId();

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == transaction.CardId);

                if (cardRecord != null)
                {
                    cardRecord.Balance += (double)request.Amount;
                    cardRecord.AvailableBalance += (double)request.Amount;
                }

                var refundTransaction = new Fabric.Data.Data.Models.CardTransaction
                {
                    Id = refundKoreId,
                    CardId = transaction.CardId,
                    VaultId = transaction.VaultId,
                    TransactionType = "REFUND",
                    Amount = (double)request.Amount,
                    Currency = transaction.Currency,
                    Reference = transactionKoreId,
                    TransactionStatus = "APPROVED",
                    CreatedAt = DateTime.UtcNow,
                    SettledAt = DateTime.UtcNow,
                    AuditTrail = $"Refund for transaction {transactionKoreId}. Reason: {request.Reason}"
                };

                _dbContext.CardTransactions.Add(refundTransaction);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("TransactionRefunded", new
                {
                    originalTransactionKoreId = transactionKoreId,
                    refundKoreId,
                    amount = request.Amount,
                    reason = request.Reason,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["refundKoreId"] = refundKoreId,
                    ["originalTransactionKoreId"] = transactionKoreId,
                    ["amount"] = request.Amount,
                    ["status"] = "completed",
                    ["refundedAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error refunding transaction {TransactionKoreId}: {Message}", transactionKoreId, ex.Message);
                await _auditTrail.LogAsync("TransactionRefundError", new { error = ex.Message, transactionKoreId, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> CreateDisputeAsync(DisputeRequest request)
        {
            try
            {
                var disputeKoreId = _koreIdService.GenerateEntityKoreId();

                _logger.LogInformation("Creating dispute {DisputeKoreId} for transaction {TransactionKoreId}",
                    disputeKoreId, request.TransactionKoreId);

                await _auditTrail.LogAsync("DisputeCreated", new
                {
                    disputeKoreId,
                    transactionKoreId = request.TransactionKoreId,
                    reasonCode = request.ReasonCode,
                    description = request.Description,
                    documentation = request.Documentation,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["disputeKoreId"] = disputeKoreId,
                    ["transactionKoreId"] = request.TransactionKoreId,
                    ["status"] = "pending_review",
                    ["reasonCode"] = request.ReasonCode,
                    ["createdAt"] = DateTime.UtcNow,
                    ["estimatedResolutionDate"] = DateTime.UtcNow.AddDays(30)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating dispute: {Message}", ex.Message);
                await _auditTrail.LogAsync("DisputeCreationError", new { error = ex.Message, request });
                throw;
            }
        }

        private TransactionStatus ParseTransactionStatus(string status)
        {
            return status?.ToUpper() switch
            {
                "PENDING" => TransactionStatus.Pending,
                "APPROVED" => TransactionStatus.Approved,
                "DECLINED" => TransactionStatus.Declined,
                "REVERSED" => TransactionStatus.Reversed,
                "SETTLED" => TransactionStatus.Settled,
                "FAILED" => TransactionStatus.Failed,
                _ => TransactionStatus.Pending
            };
        }
    }
}
