using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    /// <summary>
    /// In-memory implementation of ITreasuryCryptoPurchaseRepository.
    /// This is a fallback implementation for development/testing.
    /// In production, use the Fabric.Data.Services.TreasuryCryptoPurchaseRepository implementation.
    /// </summary>
    public class InMemoryTreasuryCryptoPurchaseRepository : ITreasuryCryptoPurchaseRepository
    {
        private readonly ILogger<InMemoryTreasuryCryptoPurchaseRepository> _logger;
        private readonly ConcurrentDictionary<Guid, TreasuryPaymentIntentModel> _intents = new();
        private readonly ConcurrentDictionary<Guid, TreasuryApprovalRecordModel> _approvals = new();
        private readonly ConcurrentDictionary<Guid, FedwireDetailsModel> _fedwireDetails = new();
        private readonly ConcurrentDictionary<Guid, TreasuryLiquidityCreditModel> _liquidityCredits = new();
        private readonly ConcurrentDictionary<Guid, MarketOrderModel> _marketOrders = new();
        private readonly ConcurrentDictionary<Guid, TreasuryCryptoWithdrawalModel> _withdrawals = new();
        private readonly ConcurrentDictionary<long, TreasuryCryptoPurchaseAuditTrailModel> _auditTrails = new();
        private readonly ConcurrentDictionary<string, WhitelistedWalletModel> _whitelistedWallets = new();
        private long _auditTrailIdCounter = 0;

        public InMemoryTreasuryCryptoPurchaseRepository(ILogger<InMemoryTreasuryCryptoPurchaseRepository> logger)
        {
            _logger = logger;
            _logger.LogWarning("Using in-memory repository for TreasuryCryptoPurchase. Data will not persist across restarts.");
        }

        #region Intent Operations

        public Task<TreasuryPaymentIntentModel?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
        {
            var intent = _intents.Values.FirstOrDefault(x => x.IdempotencyKey == idempotencyKey);
            return Task.FromResult(intent); // Production: sync result wrapped
        }

        public Task<TreasuryPaymentIntentModel?> GetIntentByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        {
            var intent = _intents.Values.FirstOrDefault(x => x.CorrelationId == correlationId);
            return Task.FromResult(intent); // Production: sync result wrapped
        }

        public Task<TreasuryPaymentIntentModel?> GetIntentByIdAsync(Guid id, CancellationToken ct = default)
        {
            _intents.TryGetValue(id, out var intent);
            return Task.FromResult(intent); // Production: sync result wrapped
        }

        public Task SaveIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            _intents[intent.Id] = intent;
            return Task.CompletedTask;
        }

        public Task UpdateIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            _intents[intent.Id] = intent;
            return Task.CompletedTask;
        }

        #endregion

        #region Approval Operations

        public Task<List<TreasuryApprovalRecordModel>> GetApprovalsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var approvals = _approvals.Values.Where(x => x.TreasuryPaymentIntentId == intentId).ToList();
            return Task.FromResult(approvals); // Production: sync result wrapped
        }

        public Task SaveApprovalAsync(TreasuryApprovalRecordModel approval, CancellationToken ct = default)
        {
            _approvals[approval.Id] = approval;
            return Task.CompletedTask;
        }

        #endregion

        #region Fedwire Operations

        public Task<FedwireDetailsModel?> GetFedwireDetailsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var details = _fedwireDetails.Values.FirstOrDefault(x => x.TreasuryPaymentIntentId == intentId);
            return Task.FromResult(details); // Production: sync result wrapped
        }

        public Task SaveFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            _fedwireDetails[details.Id] = details;
            return Task.CompletedTask;
        }

        public Task UpdateFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            _fedwireDetails[details.Id] = details;
            return Task.CompletedTask;
        }

        #endregion

        #region Liquidity Credit Operations

        public Task<TreasuryLiquidityCreditModel?> GetLiquidityCreditForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var credit = _liquidityCredits.Values.FirstOrDefault(x => x.TreasuryPaymentIntentId == intentId);
            return Task.FromResult(credit); // Production: sync result wrapped
        }

        public Task SaveLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            _liquidityCredits[credit.Id] = credit;
            return Task.CompletedTask;
        }

        public Task UpdateLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            _liquidityCredits[credit.Id] = credit;
            return Task.CompletedTask;
        }

        #endregion

        #region Market Order Operations

        public Task<MarketOrderModel?> GetMarketOrderForCreditAsync(Guid creditId, CancellationToken ct = default)
        {
            var order = _marketOrders.Values.FirstOrDefault(x => x.LiquidityCreditId == creditId);
            return Task.FromResult(order); // Production: sync result wrapped
        }

        public Task SaveMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            _marketOrders[order.Id] = order;
            return Task.CompletedTask;
        }

        public Task UpdateMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            _marketOrders[order.Id] = order;
            return Task.CompletedTask;
        }

        #endregion

        #region Withdrawal Operations

        public Task<TreasuryCryptoWithdrawalModel?> GetWithdrawalForOrderAsync(Guid orderId, CancellationToken ct = default)
        {
            var withdrawal = _withdrawals.Values.FirstOrDefault(x => x.MarketOrderId == orderId);
            return Task.FromResult(withdrawal); // Production: sync result wrapped
        }

        public Task SaveWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            _withdrawals[withdrawal.Id] = withdrawal;
            return Task.CompletedTask;
        }

        public Task UpdateWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            _withdrawals[withdrawal.Id] = withdrawal;
            return Task.CompletedTask;
        }

        #endregion

        #region Audit Operations

        public Task<string?> GetLastAuditHashAsync(string correlationId, CancellationToken ct = default)
        {
            var lastEvent = _auditTrails.Values
                .Where(x => x.CorrelationId == correlationId)
                .OrderByDescending(x => x.Id)
                .FirstOrDefault();
            return Task.FromResult(lastEvent?.SignedHash); // Production: sync result wrapped
        }

        public Task SaveAuditEventAsync(TreasuryCryptoPurchaseAuditTrailModel auditEvent, CancellationToken ct = default)
        {
            var id = Interlocked.Increment(ref _auditTrailIdCounter);
            auditEvent.Id = id;
            _auditTrails[id] = auditEvent;
            return Task.CompletedTask;
        }

        public Task<List<TreasuryCryptoPurchaseAuditTrailModel>> GetAuditEventsAsync(string correlationId, CancellationToken ct = default)
        {
            var events = _auditTrails.Values
                .Where(x => x.CorrelationId == correlationId)
                .OrderBy(x => x.Id)
                .ToList();
            return Task.FromResult(events); // Production: sync result wrapped
        }

        #endregion

        #region Whitelist Operations

        public Task<WhitelistedWalletModel?> GetWhitelistedWalletAsync(string address, string network, CancellationToken ct = default)
        {
            var key = $"{address.ToLowerInvariant()}:{network}";
            _whitelistedWallets.TryGetValue(key, out var wallet);
            return Task.FromResult(wallet); // Production: sync result wrapped
        }

        public Task SaveWhitelistedWalletAsync(WhitelistedWalletModel wallet, CancellationToken ct = default)
        {
            var key = $"{wallet.Address.ToLowerInvariant()}:{wallet.Network}";
            _whitelistedWallets[key] = wallet;
            return Task.CompletedTask;
        }

        #endregion
    }
}
