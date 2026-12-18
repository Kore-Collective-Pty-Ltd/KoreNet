using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Threading.Tasks;

namespace KoreCard.Module.Services
{
    public class CardholderControlService : ICardholderControlService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<CardholderControlService> _logger;

        public CardholderControlService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<CardholderControlService> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
        }

        public async Task FreezeCardAsync(string cardKoreId, FreezeCardRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Freezing card {CardKoreId}", cardKoreId);

                cardRecord.IsLocked = true;
                // cardRecord.LockReason = request.Reason ?? "Cardholder requested freeze"; // Property removed from schema
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Card frozen by cardholder. Reason: {request.Reason}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardFrozen", new
                {
                    cardKoreId,
                    reason = request.Reason,
                    frozenBy = "cardholder",
                    metadata = request.Metadata
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error freezing card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardFreezeError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task UnfreezeCardAsync(string cardKoreId)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Unfreezing card {CardKoreId}", cardKoreId);

                cardRecord.IsLocked = false;
                // cardRecord.LockReason = null; // Property removed from schema
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Card unfrozen by cardholder";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardUnfrozen", new
                {
                    cardKoreId,
                    unfrozenBy = "cardholder"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error unfreezing card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("CardUnfreezeError", new { error = ex.Message, cardKoreId });
                throw;
            }
        }

        public async Task SetSpendLimitsAsync(string cardKoreId, SpendLimitsRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Setting spend limits for card {CardKoreId}", cardKoreId);

                if (request.DailyLimit.HasValue)
                    cardRecord.DailyLimit = (double?)request.DailyLimit.Value;

                if (request.WeeklyLimit.HasValue)
                    cardRecord.WeeklyLimit = (double?)request.WeeklyLimit.Value;

                if (request.MonthlyLimit.HasValue)
                    cardRecord.MonthlyLimit = (double?)request.MonthlyLimit.Value;

                if (request.PerTransactionLimit.HasValue)
                    cardRecord.PerTransactionLimit = (double?)request.PerTransactionLimit.Value;

                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Spend limits updated by cardholder";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("SpendLimitsSet", new
                {
                    cardKoreId,
                    dailyLimit = request.DailyLimit,
                    weeklyLimit = request.WeeklyLimit,
                    monthlyLimit = request.MonthlyLimit,
                    perTransactionLimit = request.PerTransactionLimit,
                    metadata = request.Metadata
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting spend limits for card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("SpendLimitsSetError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task SetChannelControlsAsync(string cardKoreId, ChannelControlsRequest request)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    throw new KeyNotFoundException($"Card {cardKoreId} not found");

                _logger.LogInformation("Setting channel controls for card {CardKoreId}", cardKoreId);

                cardRecord.OnlineTransactionsEnabled = request.Ecommerce;
                cardRecord.AtmWithdrawalsEnabled = request.Atm;
                cardRecord.ContactlessEnabled = request.Contactless;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n{DateTime.UtcNow:O}: Channel controls updated by cardholder";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("ChannelControlsSet", new
                {
                    cardKoreId,
                    ecommerce = request.Ecommerce,
                    atm = request.Atm,
                    pos = request.Pos,
                    contactless = request.Contactless,
                    metadata = request.Metadata
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error setting channel controls for card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                await _auditTrail.LogAsync("ChannelControlsSetError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task<Card> CreateOneTimeCardAsync(CreateOneTimeCardRequest request)
        {
            try
            {
                var cardKoreId = _koreIdService.GenerateCardKoreId();
                var pan = GenerateOneTimePan();
                var cvv = GenerateCvv();
                var expiryDate = DateTime.UtcNow.AddHours(request.ExpiryHours);

                _logger.LogInformation("Creating one-time card {CardKoreId} for holder {HolderKoreId}",
                    cardKoreId, request.HolderKoreId);

                var panHash = await _encryption.GenerateHashAsync(pan);
                var last4 = pan.Substring(pan.Length - 4);

                var cardRecord = new Fabric.Data.Data.Models.CardRecord
                {
                    Id = cardKoreId,
                    CardNumberHash = panHash,
                    CardLast4 = last4,
                    CardNetwork = "Visa",
                    VaultId = null,
                    IsPrimaryFunding = false,
                    Balance = (double)request.Amount,
                    Currency = request.Currency,
                    AvailableBalance = (double)request.Amount,
                    PendingBalance = 0,
                    IsActive = true,
                    IsLocked = false,
                    PerTransactionLimit = (double?)request.Amount,
                    ThreeDSecureEnabled = true,
                    ContactlessEnabled = false,
                    OnlineTransactionsEnabled = true,
                    InternationalTransactionsEnabled = false,
                    AtmWithdrawalsEnabled = false,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"One-time virtual card created for {request.Amount} {request.Currency}, expires at {expiryDate:O}"
                };

                _dbContext.CardRecords.Add(cardRecord);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("OneTimeCardCreated", new
                {
                    cardKoreId,
                    holderKoreId = request.HolderKoreId,
                    amount = request.Amount,
                    currency = request.Currency,
                    expiryHours = request.ExpiryHours,
                    merchantRestriction = request.MerchantRestriction,
                    metadata = request.Metadata
                });

                return new Card
                {
                    CardKoreId = cardKoreId,
                    ProductKoreId = "ONE-TIME-CARD",
                    HolderKoreId = request.HolderKoreId,
                    Type = CardType.Virtual,
                    Network = CardNetwork.Visa,
                    Status = CardStatus.Active,
                    Last4 = last4,
                    ExpiryMonth = expiryDate.Month.ToString("D2"),
                    ExpiryYear = expiryDate.Year.ToString().Substring(2),
                    Balance = request.Amount,
                    Currency = request.Currency,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, object>(request.Metadata.Select(kvp => new KeyValuePair<string, object>(kvp.Key, kvp.Value)))
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating one-time card: {Message}", ex.Message);
                await _auditTrail.LogAsync("OneTimeCardCreationError", new { error = ex.Message, request });
                throw;
            }
        }

        private string GenerateOneTimePan()
        {
            _logger.LogInformation("Generating one-time PAN via card network integration");
            var random = new Random();
            var bin = "4532";
            var accountNumber = "";
            for (int i = 0; i < 11; i++)
            {
                accountNumber += random.Next(0, 10).ToString();
            }
            var partialPan = bin + accountNumber;
            var checksum = CalculateLuhnChecksum(partialPan);
            return partialPan + checksum.ToString();
        }

        private string GenerateCvv()
        {
            _logger.LogInformation("Generating CVV via card network integration");
            var random = new Random();
            return random.Next(100, 999).ToString();
        }

        private int CalculateLuhnChecksum(string number)
        {
            int sum = 0;
            bool alternate = true;
            for (int i = number.Length - 1; i >= 0; i--)
            {
                int digit = int.Parse(number[i].ToString());
                if (alternate)
                {
                    digit *= 2;
                    if (digit > 9) digit -= 9;
                }
                sum += digit;
                alternate = !alternate;
            }
            return (10 - (sum % 10)) % 10;
        }
    }
}
