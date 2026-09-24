using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Common.Fabric.Services.TreasuryCryptoPurchase;

namespace Fabric.Data.Services
{
    public class TreasuryCryptoPurchaseRepository : ITreasuryCryptoPurchaseRepository
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<TreasuryCryptoPurchaseRepository> _logger;

        public TreasuryCryptoPurchaseRepository(
            FabricDbContext dbContext,
            ILogger<TreasuryCryptoPurchaseRepository> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        #region Intent Operations

        public async Task<TreasuryPaymentIntentModel?> FindByIdempotencyKeyAsync(string idempotencyKey, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryPaymentIntents
                .FirstOrDefaultAsync(x => x.IdempotencyKey == idempotencyKey, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task<TreasuryPaymentIntentModel?> GetIntentByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryPaymentIntents
                .FirstOrDefaultAsync(x => x.CorrelationId == correlationId, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task<TreasuryPaymentIntentModel?> GetIntentByIdAsync(Guid id, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryPaymentIntents
                .FirstOrDefaultAsync(x => x.Id == id, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            var entity = MapToEntity(intent);
            _dbContext.TreasuryPaymentIntents.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task UpdateIntentAsync(TreasuryPaymentIntentModel intent, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryPaymentIntents.FindAsync(new object[] { intent.Id }, ct);
            if (entity != null)
            {
                UpdateEntity(entity, intent);
                await _dbContext.SaveChangesAsync(ct);
            }
        }

        #endregion

        #region Approval Operations

        public async Task<List<TreasuryApprovalRecordModel>> GetApprovalsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var entities = await _dbContext.TreasuryApprovalRecords
                .Where(x => x.TreasuryPaymentIntentId == intentId)
                .ToListAsync(ct);
            return entities.Select(MapToModel).ToList();
        }

        public async Task SaveApprovalAsync(TreasuryApprovalRecordModel approval, CancellationToken ct = default)
        {
            var entity = MapToEntity(approval);
            _dbContext.TreasuryApprovalRecords.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        #endregion

        #region Fedwire Operations

        public async Task<FedwireDetailsModel?> GetFedwireDetailsForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryFedwireDetails
                .FirstOrDefaultAsync(x => x.TreasuryPaymentIntentId == intentId, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            var entity = MapToEntity(details);
            _dbContext.TreasuryFedwireDetails.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task UpdateFedwireDetailsAsync(FedwireDetailsModel details, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryFedwireDetails.FindAsync(new object[] { details.Id }, ct);
            if (entity != null)
            {
                UpdateEntity(entity, details);
                await _dbContext.SaveChangesAsync(ct);
            }
        }

        #endregion

        #region Liquidity Credit Operations

        public async Task<TreasuryLiquidityCreditModel?> GetLiquidityCreditForIntentAsync(Guid intentId, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryLiquidityCredits
                .FirstOrDefaultAsync(x => x.TreasuryPaymentIntentId == intentId, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            var entity = MapToEntity(credit);
            _dbContext.TreasuryLiquidityCredits.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task UpdateLiquidityCreditAsync(TreasuryLiquidityCreditModel credit, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryLiquidityCredits.FindAsync(new object[] { credit.Id }, ct);
            if (entity != null)
            {
                UpdateEntity(entity, credit);
                await _dbContext.SaveChangesAsync(ct);
            }
        }

        #endregion

        #region Market Order Operations

        public async Task<MarketOrderModel?> GetMarketOrderForCreditAsync(Guid creditId, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryMarketOrders
                .FirstOrDefaultAsync(x => x.LiquidityCreditId == creditId, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            var entity = MapToEntity(order);
            _dbContext.TreasuryMarketOrders.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task UpdateMarketOrderAsync(MarketOrderModel order, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryMarketOrders.FindAsync(new object[] { order.Id }, ct);
            if (entity != null)
            {
                UpdateEntity(entity, order);
                await _dbContext.SaveChangesAsync(ct);
            }
        }

        #endregion

        #region Withdrawal Operations

        public async Task<TreasuryCryptoWithdrawalModel?> GetWithdrawalForOrderAsync(Guid orderId, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryCryptoPurchaseWithdrawals
                .FirstOrDefaultAsync(x => x.MarketOrderId == orderId, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            var entity = MapToEntity(withdrawal);
            _dbContext.TreasuryCryptoPurchaseWithdrawals.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task UpdateWithdrawalAsync(TreasuryCryptoWithdrawalModel withdrawal, CancellationToken ct = default)
        {
            var entity = await _dbContext.TreasuryCryptoPurchaseWithdrawals.FindAsync(new object[] { withdrawal.Id }, ct);
            if (entity != null)
            {
                UpdateEntity(entity, withdrawal);
                await _dbContext.SaveChangesAsync(ct);
            }
        }

        #endregion

        #region Audit Operations

        public async Task<string?> GetLastAuditHashAsync(string correlationId, CancellationToken ct = default)
        {
            var lastEvent = await _dbContext.TreasuryCryptoPurchaseAuditTrail
                .Where(x => x.CorrelationId == correlationId)
                .OrderByDescending(x => x.Id)
                .FirstOrDefaultAsync(ct);
            return lastEvent?.SignedHash;
        }

        public async Task SaveAuditEventAsync(TreasuryCryptoPurchaseAuditTrailModel auditEvent, CancellationToken ct = default)
        {
            var entity = MapToEntity(auditEvent);
            _dbContext.TreasuryCryptoPurchaseAuditTrail.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        public async Task<List<TreasuryCryptoPurchaseAuditTrailModel>> GetAuditEventsAsync(string correlationId, CancellationToken ct = default)
        {
            var entities = await _dbContext.TreasuryCryptoPurchaseAuditTrail
                .Where(x => x.CorrelationId == correlationId)
                .OrderBy(x => x.Id)
                .ToListAsync(ct);
            return entities.Select(MapToModel).ToList();
        }

        #endregion

        #region Whitelist Operations

        public async Task<WhitelistedWalletModel?> GetWhitelistedWalletAsync(string address, string network, CancellationToken ct = default)
        {
            var normalizedAddress = address.ToLowerInvariant();
            var entity = await _dbContext.TreasuryWhitelistedWallets
                .FirstOrDefaultAsync(x => x.Address == normalizedAddress && x.Network == network, ct);
            return entity != null ? MapToModel(entity) : null;
        }

        public async Task SaveWhitelistedWalletAsync(WhitelistedWalletModel wallet, CancellationToken ct = default)
        {
            var entity = MapToEntity(wallet);
            _dbContext.TreasuryWhitelistedWallets.Add(entity);
            await _dbContext.SaveChangesAsync(ct);
        }

        #endregion

        #region Mapping Methods

        private static TreasuryPaymentIntentModel MapToModel(TreasuryPaymentIntentEntity entity)
        {
            return new TreasuryPaymentIntentModel
            {
                Id = entity.Id,
                CorrelationId = entity.CorrelationId,
                KoreId = entity.KoreId,
                AmountUsd = entity.AmountUsd,
                SourceBank = entity.SourceBank,
                Rail = entity.Rail,
                Asset = entity.Asset,
                OrderType = entity.OrderType,
                WithdrawalNetwork = entity.WithdrawalNetwork,
                DestinationWalletErc20 = entity.DestinationWalletErc20,
                RequestedByKoreId = entity.RequestedByKoreId,
                DeadlineUtc = entity.DeadlineUtc,
                Memo = entity.Memo,
                Status = (Common.Fabric.Services.TreasuryCryptoPurchase.TreasuryPaymentIntentStatus)(int)entity.Status,
                IdempotencyKey = entity.IdempotencyKey,
                RequiredApprovers = entity.RequiredApprovers,
                CurrentApprovers = entity.CurrentApprovers,
                Metadata = entity.Metadata,
                CreatedAt = entity.CreatedAt,
                UpdatedAt = entity.UpdatedAt ?? entity.CreatedAt,
                CompletedAt = entity.CompletedAt,
                ErrorMessage = entity.ErrorMessage,
                ErrorCode = entity.ErrorCode
            };
        }

        private static TreasuryPaymentIntentEntity MapToEntity(TreasuryPaymentIntentModel model)
        {
            return new TreasuryPaymentIntentEntity
            {
                Id = model.Id,
                CorrelationId = model.CorrelationId,
                KoreId = model.KoreId,
                AmountUsd = model.AmountUsd,
                SourceBank = model.SourceBank,
                Rail = model.Rail,
                Asset = model.Asset,
                OrderType = model.OrderType,
                WithdrawalNetwork = model.WithdrawalNetwork,
                DestinationWalletErc20 = model.DestinationWalletErc20,
                RequestedByKoreId = model.RequestedByKoreId,
                DeadlineUtc = model.DeadlineUtc ?? DateTime.UtcNow.AddHours(24),
                Memo = model.Memo,
                Status = (Fabric.Data.Entities.TreasuryPaymentIntentStatus)(int)model.Status,
                IdempotencyKey = model.IdempotencyKey,
                RequiredApprovers = model.RequiredApprovers,
                CurrentApprovers = model.CurrentApprovers,
                Metadata = model.Metadata,
                CreatedAt = model.CreatedAt,
                UpdatedAt = model.UpdatedAt,
                CompletedAt = model.CompletedAt,
                ErrorMessage = model.ErrorMessage,
                ErrorCode = model.ErrorCode
            };
        }

        private static void UpdateEntity(TreasuryPaymentIntentEntity entity, TreasuryPaymentIntentModel model)
        {
            entity.Status = (Fabric.Data.Entities.TreasuryPaymentIntentStatus)(int)model.Status;
            entity.CurrentApprovers = model.CurrentApprovers;
            entity.UpdatedAt = model.UpdatedAt;
            entity.CompletedAt = model.CompletedAt;
            entity.ErrorMessage = model.ErrorMessage;
            entity.ErrorCode = model.ErrorCode;
        }

        private static TreasuryApprovalRecordModel MapToModel(TreasuryApprovalRecordEntity entity)
        {
            return new TreasuryApprovalRecordModel
            {
                Id = entity.Id,
                TreasuryPaymentIntentId = entity.TreasuryPaymentIntentId,
                ApproverKoreId = entity.ApproverKoreId,
                Signature = entity.Signature,
                SignatureType = entity.SignatureType,
                ApprovedAt = entity.ApprovedAt,
                ApprovalComment = entity.ApprovalComment,
                PayloadHash = entity.PayloadHash
            };
        }

        private static TreasuryApprovalRecordEntity MapToEntity(TreasuryApprovalRecordModel model)
        {
            return new TreasuryApprovalRecordEntity
            {
                Id = model.Id,
                TreasuryPaymentIntentId = model.TreasuryPaymentIntentId,
                ApproverKoreId = model.ApproverKoreId,
                Signature = model.Signature,
                SignatureType = model.SignatureType,
                ApprovedAt = model.ApprovedAt,
                ApprovalComment = model.ApprovalComment,
                PayloadHash = model.PayloadHash
            };
        }

        private static FedwireDetailsModel MapToModel(FedwireDetailsEntity entity)
        {
            return new FedwireDetailsModel
            {
                Id = entity.Id,
                TreasuryPaymentIntentId = entity.TreasuryPaymentIntentId,
                IMAD = entity.IMAD,
                OMAD = entity.OMAD,
                Sender = entity.Sender,
                SenderABA = entity.SenderABA,
                Receiver = entity.Receiver,
                ReceiverABA = entity.ReceiverABA,
                Status = entity.Status,
                Amount = entity.Amount,
                Currency = entity.Currency,
                FedReference = entity.FedReference,
                CreatedAt = entity.CreatedAt,
                AckAt = entity.AckAt,
                SettledAt = entity.SettledAt,
                RawAckPayload = entity.RawAckPayload
            };
        }

        private static FedwireDetailsEntity MapToEntity(FedwireDetailsModel model)
        {
            return new FedwireDetailsEntity
            {
                Id = model.Id,
                TreasuryPaymentIntentId = model.TreasuryPaymentIntentId,
                IMAD = model.IMAD,
                OMAD = model.OMAD,
                Sender = model.Sender,
                SenderABA = model.SenderABA,
                Receiver = model.Receiver,
                ReceiverABA = model.ReceiverABA,
                Status = model.Status,
                Amount = model.Amount,
                Currency = model.Currency,
                FedReference = model.FedReference,
                CreatedAt = model.CreatedAt,
                AckAt = model.AckAt,
                SettledAt = model.SettledAt,
                RawAckPayload = model.RawAckPayload
            };
        }

        private static void UpdateEntity(FedwireDetailsEntity entity, FedwireDetailsModel model)
        {
            entity.OMAD = model.OMAD;
            entity.Status = model.Status;
            entity.AckAt = model.AckAt;
            entity.SettledAt = model.SettledAt;
            entity.RawAckPayload = model.RawAckPayload;
        }

        private static TreasuryLiquidityCreditModel MapToModel(TreasuryLiquidityCreditEntity entity)
        {
            return new TreasuryLiquidityCreditModel
            {
                Id = entity.Id,
                TreasuryPaymentIntentId = entity.TreasuryPaymentIntentId,
                AmountUsd = entity.AmountUsd,
                CreditedAt = entity.CreditedAt,
                Status = entity.Status,
                LiquidityPoolId = entity.LiquidityPoolId,
                CreditReference = entity.CreditReference,
                BalanceBefore = entity.BalanceBefore,
                BalanceAfter = entity.BalanceAfter,
                LedgerEntryHash = entity.LedgerEntryHash,
                CreatedAt = entity.CreatedAt
            };
        }

        private static TreasuryLiquidityCreditEntity MapToEntity(TreasuryLiquidityCreditModel model)
        {
            return new TreasuryLiquidityCreditEntity
            {
                Id = model.Id,
                TreasuryPaymentIntentId = model.TreasuryPaymentIntentId,
                AmountUsd = model.AmountUsd,
                CreditedAt = model.CreditedAt,
                Status = model.Status,
                LiquidityPoolId = model.LiquidityPoolId,
                CreditReference = model.CreditReference,
                BalanceBefore = model.BalanceBefore,
                BalanceAfter = model.BalanceAfter,
                LedgerEntryHash = model.LedgerEntryHash,
                CreatedAt = model.CreatedAt
            };
        }

        private static void UpdateEntity(TreasuryLiquidityCreditEntity entity, TreasuryLiquidityCreditModel model)
        {
            entity.Status = model.Status;
            entity.CreditedAt = model.CreditedAt;
            entity.BalanceAfter = model.BalanceAfter;
            entity.LedgerEntryHash = model.LedgerEntryHash;
        }

        private static MarketOrderModel MapToModel(MarketOrderEntity entity)
        {
            return new MarketOrderModel
            {
                Id = entity.Id,
                LiquidityCreditId = entity.LiquidityCreditId,
                Asset = entity.Asset,
                Side = entity.Side,
                Type = entity.Type,
                QuoteAmountUsd = entity.QuoteAmountUsd,
                FilledAmount = entity.FilledAmount,
                AvgPrice = entity.AvgPrice,
                ExternalRef = entity.ExternalRef,
                Exchange = entity.Exchange,
                Status = (Common.Fabric.Services.TreasuryCryptoPurchase.MarketOrderStatus)(int)entity.Status,
                CreatedAt = entity.CreatedAt,
                FilledAt = entity.FilledAt,
                RawOrderResponse = entity.RawOrderResponse
            };
        }

        private static MarketOrderEntity MapToEntity(MarketOrderModel model)
        {
            return new MarketOrderEntity
            {
                Id = model.Id,
                LiquidityCreditId = model.LiquidityCreditId,
                Asset = model.Asset,
                Side = model.Side,
                Type = model.Type,
                QuoteAmountUsd = model.QuoteAmountUsd,
                FilledAmount = model.FilledAmount,
                AvgPrice = model.AvgPrice,
                ExternalRef = model.ExternalRef,
                Exchange = model.Exchange,
                Status = (Fabric.Data.Entities.MarketOrderStatus)(int)model.Status,
                CreatedAt = model.CreatedAt,
                FilledAt = model.FilledAt,
                RawOrderResponse = model.RawOrderResponse
            };
        }

        private static void UpdateEntity(MarketOrderEntity entity, MarketOrderModel model)
        {
            entity.ExternalRef = model.ExternalRef;
            entity.Exchange = model.Exchange;
            entity.FilledAmount = model.FilledAmount;
            entity.AvgPrice = model.AvgPrice;
            entity.Status = (Fabric.Data.Entities.MarketOrderStatus)(int)model.Status;
            entity.FilledAt = model.FilledAt;
            entity.RawOrderResponse = model.RawOrderResponse;
        }

        private static TreasuryCryptoWithdrawalModel MapToModel(TreasuryCryptoPurchaseWithdrawalEntity entity)
        {
            return new TreasuryCryptoWithdrawalModel
            {
                Id = entity.Id,
                MarketOrderId = entity.MarketOrderId,
                Asset = entity.Asset,
                Network = entity.Network,
                Amount = entity.Amount,
                DestinationAddress = entity.DestinationAddress,
                TxId = entity.TxId,
                Status = (Common.Fabric.Services.TreasuryCryptoPurchase.CryptoWithdrawalStatus)(int)entity.Status,
                EstimatedGasUsd = entity.EstimatedGasUsd,
                ActualGasUsd = entity.ActualGasUsd,
                GasPriceGwei = entity.GasPriceGwei,
                GasLimit = entity.GasLimit,
                CurrentConfirmations = entity.CurrentConfirmations,
                RequiredConfirmations = entity.RequiredConfirmations,
                BlockNumber = entity.BlockNumber,
                BlockHash = entity.BlockHash,
                CreatedAt = entity.CreatedAt,
                TxIdAssignedAt = entity.TxIdAssignedAt,
                ConfirmedAt = entity.ConfirmedAt,
                CompletedAt = entity.CompletedAt,
                WithdrawalId = entity.WithdrawalId,
                ErrorMessage = entity.ErrorMessage,
                RawWithdrawalResponse = entity.RawWithdrawalResponse
            };
        }

        private static TreasuryCryptoPurchaseWithdrawalEntity MapToEntity(TreasuryCryptoWithdrawalModel model)
        {
            return new TreasuryCryptoPurchaseWithdrawalEntity
            {
                Id = model.Id,
                MarketOrderId = model.MarketOrderId,
                Asset = model.Asset,
                Network = model.Network,
                Amount = model.Amount,
                DestinationAddress = model.DestinationAddress,
                TxId = model.TxId,
                Status = (Fabric.Data.Entities.CryptoWithdrawalStatus)(int)model.Status,
                EstimatedGasUsd = model.EstimatedGasUsd,
                ActualGasUsd = model.ActualGasUsd,
                GasPriceGwei = model.GasPriceGwei,
                GasLimit = model.GasLimit,
                CurrentConfirmations = model.CurrentConfirmations ?? 0,
                RequiredConfirmations = model.RequiredConfirmations,
                BlockNumber = model.BlockNumber,
                BlockHash = model.BlockHash,
                CreatedAt = model.CreatedAt,
                TxIdAssignedAt = model.TxIdAssignedAt,
                ConfirmedAt = model.ConfirmedAt,
                CompletedAt = model.CompletedAt,
                WithdrawalId = model.WithdrawalId,
                ErrorMessage = model.ErrorMessage,
                RawWithdrawalResponse = model.RawWithdrawalResponse
            };
        }

        private static void UpdateEntity(TreasuryCryptoPurchaseWithdrawalEntity entity, TreasuryCryptoWithdrawalModel model)
        {
            entity.TxId = model.TxId;
            entity.Status = (Fabric.Data.Entities.CryptoWithdrawalStatus)(int)model.Status;
            entity.EstimatedGasUsd = model.EstimatedGasUsd;
            entity.ActualGasUsd = model.ActualGasUsd;
            entity.GasPriceGwei = model.GasPriceGwei;
            entity.GasLimit = model.GasLimit;
            entity.CurrentConfirmations = model.CurrentConfirmations ?? 0;
            entity.BlockNumber = model.BlockNumber;
            entity.BlockHash = model.BlockHash;
            entity.TxIdAssignedAt = model.TxIdAssignedAt;
            entity.ConfirmedAt = model.ConfirmedAt;
            entity.CompletedAt = model.CompletedAt;
            entity.WithdrawalId = model.WithdrawalId;
            entity.ErrorMessage = model.ErrorMessage;
            entity.RawWithdrawalResponse = model.RawWithdrawalResponse;
        }

        private static TreasuryCryptoPurchaseAuditTrailModel MapToModel(TreasuryCryptoPurchaseAuditTrailEntity entity)
        {
            return new TreasuryCryptoPurchaseAuditTrailModel
            {
                Id = entity.Id,
                CorrelationId = entity.CorrelationId,
                EventType = entity.EventType,
                PayloadJson = entity.PayloadJson,
                SignedHash = entity.SignedHash,
                PreviousHash = entity.PreviousHash,
                CreatedAt = entity.CreatedAt
            };
        }

        private static TreasuryCryptoPurchaseAuditTrailEntity MapToEntity(TreasuryCryptoPurchaseAuditTrailModel model)
        {
            return new TreasuryCryptoPurchaseAuditTrailEntity
            {
                CorrelationId = model.CorrelationId,
                EventType = model.EventType,
                PayloadJson = model.PayloadJson,
                SignedHash = model.SignedHash,
                PreviousHash = model.PreviousHash,
                CreatedAt = model.CreatedAt
            };
        }

        private static WhitelistedWalletModel MapToModel(WhitelistedWalletEntity entity)
        {
            return new WhitelistedWalletModel
            {
                Id = entity.Id,
                Address = entity.Address,
                Network = entity.Network,
                Label = entity.Label,
                AddedByKoreId = entity.AddedByKoreId,
                AddedAt = entity.AddedAt,
                IsActive = entity.IsActive,
                SanctionsScreened = entity.SanctionsScreened,
                LastSanctionsCheckAt = entity.LastSanctionsCheckAt
            };
        }

        private static WhitelistedWalletEntity MapToEntity(WhitelistedWalletModel model)
        {
            return new WhitelistedWalletEntity
            {
                Id = model.Id,
                Address = model.Address.ToLowerInvariant(),
                Network = model.Network,
                Label = model.Label,
                AddedByKoreId = model.AddedByKoreId,
                AddedAt = model.AddedAt,
                IsActive = model.IsActive,
                SanctionsScreened = model.SanctionsScreened,
                LastSanctionsCheckAt = model.LastSanctionsCheckAt
            };
        }

        #endregion
    }
}
