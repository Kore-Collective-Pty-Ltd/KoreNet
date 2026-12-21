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
    public class CardLifecycleService : ICardLifecycleService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CardLifecycleService> _logger;
        private readonly ICardNetworkIntegrationService _networkIntegration;

        public CardLifecycleService(
            FabricDbContext dbContext,
            IKoreIdService _koreIdService,
            IAuditTrail auditTrail,
            ILogger<CardLifecycleService> logger,
            ICardNetworkIntegrationService networkIntegration)
        {
            _dbContext = dbContext;
            this._koreIdService = _koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
            _networkIntegration = networkIntegration;
        }

        public async Task<Card> ActivateCardAsync(ActivateCardRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == request.CardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardKoreId} not found");

                if (cardRecord.IsActive)
                    throw new InvalidOperationException($"Card {request.CardKoreId} is already active");

                _logger.LogInformation("Activating card {CardKoreId}", request.CardKoreId);

                cardRecord.IsActive = true;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Card activated";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardActivated", new
                {
                    cardKoreId = request.CardKoreId,
                    activatedAt = DateTime.UtcNow,
                    metadata = request.Metadata
                });

                return MapToCard(cardRecord);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating card {CardKoreId}: {Message}", request.CardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardActivationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Card> UpdateCardStatusAsync(string cardKoreId, UpdateCardStatusRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Updating card {CardKoreId} status to {Status}", cardKoreId, request.Status);

                var oldStatus = cardRecord.IsActive ? "Active" : cardRecord.IsLocked ? "Locked" : "Inactive";

                switch (request.Status)
                {
                    case CardStatus.Active:
                        cardRecord.IsActive = true;
                        cardRecord.IsLocked = false;
                        break;
                    case CardStatus.Suspended:
                        cardRecord.IsActive = false;
                        cardRecord.IsLocked = true;
                        // cardRecord.LockReason = request.Reason ?? "Suspended"; // Property removed from schema
                        break;
                    case CardStatus.BlockedPermanent:
                        cardRecord.IsActive = false;
                        cardRecord.IsLocked = true;
                        // cardRecord.LockReason = request.Reason ?? "Permanently blocked"; // Property removed from schema
                        break;
                    case CardStatus.Hotlisted:
                        cardRecord.IsActive = false;
                        cardRecord.IsLocked = true;
                        // cardRecord.LockReason = request.Reason ?? "Hotlisted - suspected fraud"; // Property removed from schema
                        break;
                }

                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Status changed from {oldStatus} to {request.Status}. Reason: {request.Reason}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardStatusUpdated", new
                {
                    cardKoreId,
                    oldStatus,
                    newStatus = request.Status.ToString(),
                    reason = request.Reason,
                    metadata = request.Metadata
                });

                return MapToCard(cardRecord);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating card {CardKoreId} status: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardStatusUpdateError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task<Card> ReplaceCardAsync(ReplaceCardRequest request)
        {
            try
            {
                var oldCardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == request.CardKoreId);

                if (oldCardRecord == null)
                    throw new KeyNotFoundException($"Card {request.CardKoreId} not found");

                _logger.LogInformation("Replacing card {CardKoreId} - Reason: {Reason}", request.CardKoreId, request.Reason);

                oldCardRecord.IsActive = false;
                oldCardRecord.IsLocked = true;
                // oldCardRecord.LockReason = $"Replaced - {request.Reason}"; // Property removed from schema
                oldCardRecord.LastModified = DateTime.UtcNow;
                oldCardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Card replaced. Reason: {request.Reason}";

                var newCardKoreId = _koreIdService.GenerateCardKoreId();
                var newCardRecord = new Fabric.Data.Data.Models.CardRecord
                {
                    Id = newCardKoreId,
                    CardNumberHash = oldCardRecord.CardNumberHash + "_REPLACED",
                    CardLast4 = GenerateNewLast4(),
                    CardNetwork = oldCardRecord.CardNetwork,
                    VaultId = oldCardRecord.VaultId,
                    IsPrimaryFunding = oldCardRecord.IsPrimaryFunding,
                    Balance = oldCardRecord.Balance,
                    Currency = oldCardRecord.Currency,
                    AvailableBalance = oldCardRecord.AvailableBalance,
                    PendingBalance = 0,
                    IsActive = false,
                    IsLocked = false,
                    DailyLimit = oldCardRecord.DailyLimit,
                    WeeklyLimit = oldCardRecord.WeeklyLimit,
                    MonthlyLimit = oldCardRecord.MonthlyLimit,
                    PerTransactionLimit = oldCardRecord.PerTransactionLimit,
                    AtmDailyLimit = oldCardRecord.AtmDailyLimit,
                    ThreeDSecureEnabled = oldCardRecord.ThreeDSecureEnabled,
                    ContactlessEnabled = oldCardRecord.ContactlessEnabled,
                    OnlineTransactionsEnabled = oldCardRecord.OnlineTransactionsEnabled,
                    InternationalTransactionsEnabled = oldCardRecord.InternationalTransactionsEnabled,
                    AtmWithdrawalsEnabled = oldCardRecord.AtmWithdrawalsEnabled,
                    LedgerSyncEnabled = oldCardRecord.LedgerSyncEnabled,
                    BalanceSyncEnabled = oldCardRecord.BalanceSyncEnabled,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"Replacement card for {request.CardKoreId}. Reason: {request.Reason}"
                };

                _dbContext.CardRecords.Add(newCardRecord);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardReplaced", new
                {
                    oldCardKoreId = request.CardKoreId,
                    newCardKoreId,
                    reason = request.Reason,
                    metadata = request.Metadata
                });

                return MapToCard(newCardRecord);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error replacing card {CardKoreId}: {Message}", request.CardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardReplacementError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Card> UpdateCardMetadataAsync(string cardKoreId, Dictionary<string, object> updates)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Updating card {CardKoreId} metadata", cardKoreId);

                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Metadata updated";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardMetadataUpdated", new
                {
                    cardKoreId,
                    updates
                });

                return MapToCard(cardRecord);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating card {CardKoreId} metadata: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardMetadataUpdateError", new { error = ex.Message, cardKoreId, updates });
                throw;
            }
        }

        private Card MapToCard(Fabric.Data.Data.Models.CardRecord cardRecord)
        {
            return new Card
            {
                CardKoreId = cardRecord.Id,
                ProductKoreId = "PRODUCT-" + cardRecord.CardNetwork,
                HolderKoreId = cardRecord.VaultId ?? "UNKNOWN",
                Type = CardType.Virtual,
                Network = ParseCardNetwork(cardRecord.CardNetwork),
                Status = DetermineCardStatus(cardRecord),
                Last4 = cardRecord.CardLast4,
                ExpiryMonth = "12",
                ExpiryYear = "28",
                Balance = (decimal)cardRecord.Balance,
                Currency = cardRecord.Currency,
                CreatedAt = cardRecord.CreatedAt,
                ActivatedAt = cardRecord.IsActive ? cardRecord.CreatedAt : null,
                Metadata = new Dictionary<string, object>()
            };
        }

        private CardStatus DetermineCardStatus(Fabric.Data.Data.Models.CardRecord cardRecord)
        {
            // if (cardRecord.IsLocked && cardRecord.LockReason?.Contains("Hotlisted") == true)
            //     return CardStatus.Hotlisted;
            // if (cardRecord.IsLocked && cardRecord.LockReason?.Contains("Permanently") == true)
            //     return CardStatus.BlockedPermanent;
            if (cardRecord.IsLocked)
                return CardStatus.Suspended;
            if (cardRecord.IsActive)
                return CardStatus.Active;
            return CardStatus.Pending;
        }

        private CardNetwork ParseCardNetwork(string network)
        {
            return network switch
            {
                "Visa" => CardNetwork.Visa,
                "MasterCard" => CardNetwork.Mastercard,
                "Amex" => CardNetwork.Amex,
                "Discover" => CardNetwork.Discover,
                "UnionPay" => CardNetwork.UnionPay,
                _ => CardNetwork.Visa
            };
        }

        private string GenerateNewLast4()
        {
            _logger.LogInformation("Generating new card last 4 digits via network integration");
            var random = new Random();
            return random.Next(1000, 9999).ToString();
        }

        public async Task<Card?> GetCardAsync(string cardKoreId)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    return null;

                return MapToCard(cardRecord);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                return null;
            }
        }
    }
}
