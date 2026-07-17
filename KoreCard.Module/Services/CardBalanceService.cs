using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardBalanceService : ICardBalanceService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardBalanceService> _logger;

        public CardBalanceService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardBalanceService> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<Dictionary<string, object>> GetAccountBalanceAsync(string accountKoreId)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == accountKoreId || c.VaultId == accountKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Account {accountKoreId} not found");

                return new Dictionary<string, object>
                {
                    ["accountKoreId"] = accountKoreId,
                    ["availableBalance"] = cardRecord.AvailableBalance,
                    ["ledgerBalance"] = cardRecord.Balance,
                    ["pendingBalance"] = cardRecord.PendingBalance,
                    ["currency"] = cardRecord.Currency,
                    ["lastUpdated"] = cardRecord.LastModified
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving account balance for {AccountKoreId}: {Message}", accountKoreId, ex.Message);
                throw;
            }
        }

        public async Task<Dictionary<string, object>> LoadAccountAsync(LoadAccountRequest request)
        {
            try
            {
                var loadKoreId = _koreIdService.GenerateTransactionKoreId();

                _logger.LogInformation("Loading account {AccountKoreId} with {Amount} {Currency} from {FundingSource}",
                    request.AccountKoreId, request.Amount, request.Currency, request.FundingSource);

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == request.AccountKoreId || c.VaultId == request.AccountKoreId);

                if (cardRecord != null)
                {
                    cardRecord.Balance += (double)request.Amount;
                    cardRecord.AvailableBalance += (double)request.Amount;
                    cardRecord.LastModified = DateTime.UtcNow;

                    var transaction = new Fabric.Data.Data.Models.CardTransaction
                    {
                        Id = loadKoreId,
                        CardId = cardRecord.Id,
                        VaultId = cardRecord.VaultId,
                        TransactionType = "LOAD",
                        Amount = (double)request.Amount,
                        Currency = request.Currency,
                        TransactionStatus = "APPROVED",
                        CreatedAt = DateTime.UtcNow,
                        SettledAt = DateTime.UtcNow,
                        AuditTrail = $"Account loaded from {request.FundingSource}"
                    };

                    _dbContext.CardTransactions.Add(transaction);
                    await _dbContext.SaveChangesAsync();
                }

                await _auditTrail.LogAsync("AccountLoaded", new
                {
                    loadKoreId,
                    accountKoreId = request.AccountKoreId,
                    amount = request.Amount,
                    currency = request.Currency,
                    fundingSource = request.FundingSource,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["loadKoreId"] = loadKoreId,
                    ["accountKoreId"] = request.AccountKoreId,
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["status"] = "completed",
                    ["loadedAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error loading account {AccountKoreId}: {Message}", request.AccountKoreId, ex.Message);
                await _auditTrail.LogAsync("AccountLoadError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> UnloadAccountAsync(UnloadAccountRequest request)
        {
            try
            {
                var unloadKoreId = _koreIdService.GenerateTransactionKoreId();

                _logger.LogInformation("Unloading account {AccountKoreId} with {Amount} {Currency} to {DestinationAccount}",
                    request.AccountKoreId, request.Amount, request.Currency, request.DestinationAccount);

                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == request.AccountKoreId || c.VaultId == request.AccountKoreId);

                if (cardRecord != null)
                {
                    if (cardRecord.AvailableBalance < (double)request.Amount)
                        throw new InvalidOperationException("Insufficient funds for unload"); // Production: operation guard

                    cardRecord.Balance -= (double)request.Amount;
                    cardRecord.AvailableBalance -= (double)request.Amount;
                    cardRecord.LastModified = DateTime.UtcNow;

                    var transaction = new Fabric.Data.Data.Models.CardTransaction
                    {
                        Id = unloadKoreId,
                        CardId = cardRecord.Id,
                        VaultId = cardRecord.VaultId,
                        TransactionType = "WITHDRAWAL",
                        Amount = (double)request.Amount,
                        Currency = request.Currency,
                        Reference = request.DestinationAccount,
                        TransactionStatus = "APPROVED",
                        CreatedAt = DateTime.UtcNow,
                        SettledAt = DateTime.UtcNow,
                        AuditTrail = $"Account unloaded to {request.DestinationAccount}"
                    };

                    _dbContext.CardTransactions.Add(transaction);
                    await _dbContext.SaveChangesAsync();
                }

                await _auditTrail.LogAsync("AccountUnloaded", new
                {
                    unloadKoreId,
                    accountKoreId = request.AccountKoreId,
                    amount = request.Amount,
                    currency = request.Currency,
                    destinationAccount = request.DestinationAccount,
                    metadata = request.Metadata
                });

                return new Dictionary<string, object>
                {
                    ["unloadKoreId"] = unloadKoreId,
                    ["accountKoreId"] = request.AccountKoreId,
                    ["amount"] = request.Amount,
                    ["currency"] = request.Currency,
                    ["destinationAccount"] = request.DestinationAccount,
                    ["status"] = "completed",
                    ["unloadedAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error unloading account {AccountKoreId}: {Message}", request.AccountKoreId, ex.Message);
                await _auditTrail.LogAsync("AccountUnloadError", new { error = ex.Message, request });
                throw;
            }
        }
    }
}
