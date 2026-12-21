using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public interface ICardLoadService
    {
        Task<CardLoadResult> CreateCardLoadAsync(CreateCardLoadRequest request);
        Task<CardLoadResult> ExecuteCardLoadAsync(string loadId);
        Task<List<CardLoadResult>> GetPendingLoadsAsync(string cardId = null, string vaultId = null);
    }

    public class CardLoadService : ICardLoadService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardLoadService> _logger;
        private readonly ILickSigner _lickSigner;

        public CardLoadService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardLoadService> logger,
            ILickSigner lickSigner)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _lickSigner = lickSigner;
        }

        public async Task<CardLoadResult> CreateCardLoadAsync(CreateCardLoadRequest request)
        {
            try
            {
                var loadId = _koreIdService.GenerateTransactionKoreId();
                
                _logger.LogInformation("Creating card load {LoadId} for card {CardId} amount {Amount} {Currency}",
                    loadId, request.CardId, request.Amount, request.Currency);

                var cardRecord = await _dbContext.CardRecords.FindAsync(request.CardId);
                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardId} not found");

                if (!cardRecord.IsActive)
                    throw new InvalidOperationException($"Card {request.CardId} is not active");

                var loadTransaction = new Fabric.Data.Data.Models.CardTransaction
                {
                    Id = loadId,
                    CardId = request.CardId,
                    VaultId = request.VaultId,
                    TransactionType = "LOAD",
                    Amount = (double)request.Amount,
                    Currency = request.Currency,
                    TransactionStatus = "PENDING",
                    SettlementStatus = "PENDING",
                    CreatedAt = DateTime.UtcNow,
                    AuditTrail = $"Card load created: {request.Amount} {request.Currency} from vault {request.VaultId}"
                };

                _dbContext.CardTransactions.Add(loadTransaction);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardLoadCreated", new
                {
                    loadId,
                    cardId = request.CardId,
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency
                });

                return new CardLoadResult
                {
                    Success = true,
                    LoadId = loadId,
                    CardId = request.CardId,
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = "PENDING",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating card load: {Message}", ex.Message);
                await _auditTrail.LogAsync("CardLoadCreationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<CardLoadResult> ExecuteCardLoadAsync(string loadId)
        {
            try
            {
                _logger.LogInformation("Executing card load {LoadId}", loadId);

                var loadTransaction = await _dbContext.CardTransactions.FindAsync(loadId);
                if (loadTransaction == null)
                    throw new KeyNotFoundException($"Load transaction {loadId} not found");

                if (loadTransaction.TransactionType != "LOAD")
                    throw new InvalidOperationException($"Transaction {loadId} is not a LOAD transaction");

                if (loadTransaction.TransactionStatus == "APPROVED" &&
                    (loadTransaction.SettlementStatus == "SETTLED" || loadTransaction.SettlementStatus == "INTERNAL_SETTLED"))
                {
                    return new CardLoadResult
                    {
                        Success = true,
                        LoadId = loadId,
                        CardId = loadTransaction.CardId,
                        VaultId = loadTransaction.VaultId,
                        Amount = (decimal)loadTransaction.Amount,
                        Currency = loadTransaction.Currency,
                        Status = "ALREADY_SETTLED",
                        CreatedAt = loadTransaction.CreatedAt,
                        SettledAt = loadTransaction.SettledAt
                    };
                }

                var cardRecord = await _dbContext.CardRecords.FindAsync(loadTransaction.CardId);
                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {loadTransaction.CardId} not found");

                loadTransaction.TransactionStatus = "APPROVED";
                // Vault-to-card loads settle on the internal ledger only; external
                // settlement requires bank/network evidence and stays PENDING.
                loadTransaction.SettlementStatus = "INTERNAL_SETTLED";
                loadTransaction.SettledAt = DateTime.UtcNow;
                loadTransaction.AuditTrail += $"\nLoad executed and settled at {DateTime.UtcNow}";

                cardRecord.Balance += loadTransaction.Amount;
                cardRecord.AvailableBalance += loadTransaction.Amount;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\nLoad settled: +{loadTransaction.Amount} {loadTransaction.Currency}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardLoadExecuted", new
                {
                    loadId,
                    cardId = loadTransaction.CardId,
                    vaultId = loadTransaction.VaultId,
                    amount = loadTransaction.Amount,
                    currency = loadTransaction.Currency,
                    newBalance = cardRecord.Balance
                });

                return new CardLoadResult
                {
                    Success = true,
                    LoadId = loadId,
                    CardId = loadTransaction.CardId,
                    VaultId = loadTransaction.VaultId,
                    Amount = (decimal)loadTransaction.Amount,
                    Currency = loadTransaction.Currency,
                    Status = "INTERNAL_SETTLED",
                    CreatedAt = loadTransaction.CreatedAt,
                    SettledAt = loadTransaction.SettledAt,
                    NewBalance = (decimal?)cardRecord.Balance
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing card load {LoadId}: {Message}", loadId, ex.Message);
                await _auditTrail.LogAsync("CardLoadExecutionError", new { error = ex.Message, loadId });
                throw;
            }
        }

        public async Task<List<CardLoadResult>> GetPendingLoadsAsync(string cardId = null, string vaultId = null)
        {
            var query = _dbContext.CardTransactions
                .Where(t => t.TransactionType == "LOAD")
                .Where(t => t.TransactionStatus != "APPROVED" ||
                            (t.SettlementStatus != "SETTLED" && t.SettlementStatus != "INTERNAL_SETTLED"));

            if (!string.IsNullOrEmpty(cardId))
                query = query.Where(t => t.CardId == cardId);

            if (!string.IsNullOrEmpty(vaultId))
                query = query.Where(t => t.VaultId == vaultId);

            var pendingLoads = await query.OrderBy(t => t.CreatedAt).ToListAsync();

            return pendingLoads.Select(t => new CardLoadResult
            {
                Success = true,
                LoadId = t.Id,
                CardId = t.CardId,
                VaultId = t.VaultId,
                Amount = (decimal)t.Amount,
                Currency = t.Currency,
                Status = $"{t.TransactionStatus}/{t.SettlementStatus}",
                CreatedAt = t.CreatedAt,
                SettledAt = t.SettledAt
            }).ToList();
        }
    }
}
