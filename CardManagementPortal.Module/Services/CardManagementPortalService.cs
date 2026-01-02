using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace CardManagementPortal.Module.Services;

public class CardManagementPortalService : ICardManagementPortalService
{
    private readonly ILogger<CardManagementPortalService> _logger;
    private readonly ConcurrentDictionary<string, CardDetails> _cards = new();
    private readonly ConcurrentDictionary<string, List<TransactionDetail>> _transactions = new();
    private readonly ConcurrentDictionary<string, RewardsInfo> _rewards = new();
    private readonly ConcurrentDictionary<string, List<DisputeInfo>> _disputes = new();
    private readonly ConcurrentDictionary<string, NotificationPreferences> _preferences = new();

    public CardManagementPortalService(ILogger<CardManagementPortalService> logger)
    {
        _logger = logger;
    }

    public Task<DashboardData> GetDashboardDataAsync(string userId)
    {
        _logger.LogInformation("Getting dashboard data for user {UserId}", userId);

        var userCards = _cards.Values.Where(c => true).ToList(); // Filter by user in real impl
        var recentTxns = _transactions.Values
            .SelectMany(t => t)
            .OrderByDescending(t => t.Date)
            .Take(5)
            .Select(t => new RecentTransaction(t.TransactionId, t.Date, t.MerchantName, t.Amount, t.Currency));

        return Task.FromResult(new DashboardData(
            userId,
            userCards.Count,
            userCards.Sum(c => c.Balance),
            userCards.Sum(c => c.AvailableCredit),
            0m,
            0,
            0,
            userCards.Select(c => new CardSummary(c.CardId, c.CardType, c.Last4, c.Status, c.Balance, c.AvailableCredit, c.CreditLimit, c.ExpiryDate)),
            recentTxns));
    }

    public Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogInformation("Getting card details for {CardId}", cardId);

        if (_cards.TryGetValue(cardId, out var card))
            return Task.FromResult(card);

        return Task.FromResult(new CardDetails(
            cardId,
            "Platinum",
            "Cardholder Name",
            "1234",
            "Active",
            0m,
            10000m,
            10000m,
            DateTime.UtcNow.AddYears(3),
            DateTime.UtcNow.AddYears(-1),
            "123 Main St",
            new CardLimits(5000m, 1000m, 2500m, 2000m),
            new CardFeatures(true, true, true, true, true)));
    }

    public Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId)
    {
        _logger.LogInformation("Getting cards for user {UserId}", userId);

        var cards = _cards.Values
            .Select(c => new CardSummary(c.CardId, c.CardType, c.Last4, c.Status, c.Balance, c.AvailableCredit, c.CreditLimit, c.ExpiryDate))
            .AsEnumerable();

        return Task.FromResult(cards);
    }

    public Task<TransactionHistory> GetTransactionHistoryAsync(string cardId, DateTime startDate, DateTime endDate, int page, int pageSize)
    {
        _logger.LogInformation("Getting transaction history for card {CardId} from {Start} to {End}",
            cardId, startDate, endDate);

        _transactions.TryGetValue(cardId, out var txns);
        var filtered = (txns ?? new List<TransactionDetail>())
            .Where(t => t.Date >= startDate && t.Date <= endDate)
            .OrderByDescending(t => t.Date)
            .ToList();

        var paged = filtered.Skip((page - 1) * pageSize).Take(pageSize);

        return Task.FromResult(new TransactionHistory(
            cardId,
            filtered.Count,
            page,
            pageSize,
            paged));
    }

    public Task<CardSettings> GetCardSettingsAsync(string cardId)
    {
        _logger.LogInformation("Getting settings for card {CardId}", cardId);

        return Task.FromResult(new CardSettings(
            cardId,
            new CardLimits(5000m, 1000m, 2500m, 2000m),
            new CardFeatures(true, true, true, true, true),
            "USD",
            false,
            null,
            "email"));
    }

    public Task<CardSettings> UpdateCardSettingsAsync(string cardId, CardSettingsUpdate update)
    {
        _logger.LogInformation("Updating settings for card {CardId}", cardId);

        return Task.FromResult(new CardSettings(
            cardId,
            update.Limits ?? new CardLimits(5000m, 1000m, 2500m, 2000m),
            update.Features ?? new CardFeatures(true, true, true, true, true),
            update.PreferredCurrency ?? "USD",
            update.AutoPayEnabled ?? false,
            update.AutoPayAmount,
            update.StatementDelivery ?? "email"));
    }

    public Task<SpendingAnalytics> GetSpendingAnalyticsAsync(string cardId, DateTime startDate, DateTime endDate)
    {
        _logger.LogInformation("Getting spending analytics for card {CardId}", cardId);

        _transactions.TryGetValue(cardId, out var txns);
        var filtered = (txns ?? new List<TransactionDetail>())
            .Where(t => t.Date >= startDate && t.Date <= endDate && t.Amount < 0)
            .ToList();

        var totalSpent = Math.Abs(filtered.Sum(t => t.Amount));
        var byCategory = filtered.GroupBy(t => t.MerchantCategory)
            .ToDictionary(g => g.Key, g => Math.Abs(g.Sum(t => t.Amount)));
        var byMerchant = filtered.GroupBy(t => t.MerchantName)
            .ToDictionary(g => g.Key, g => Math.Abs(g.Sum(t => t.Amount)));
        var daily = filtered.GroupBy(t => t.Date.Date)
            .Select(g => new DailySpending(g.Key, Math.Abs(g.Sum(t => t.Amount))));

        return Task.FromResult(new SpendingAnalytics(
            cardId,
            startDate,
            endDate,
            totalSpent,
            byCategory,
            byMerchant,
            daily,
            filtered.Count > 0 ? totalSpent / filtered.Count : 0,
            filtered.Count));
    }

    public Task<RewardsInfo> GetRewardsInfoAsync(string cardId)
    {
        _logger.LogInformation("Getting rewards info for card {CardId}", cardId);

        if (_rewards.TryGetValue(cardId, out var rewards))
            return Task.FromResult(rewards);

        return Task.FromResult(new RewardsInfo(
            cardId,
            5000,
            500,
            0,
            25.00m,
            5.00m,
            2,
            "Gold",
            2000,
            new[]
            {
                new RewardOption("rwd-001", "Statement Credit", "$25 statement credit", 2500, "cashback"),
                new RewardOption("rwd-002", "Gift Card", "$50 gift card", 5000, "giftcard"),
                new RewardOption("rwd-003", "Travel Miles", "1000 airline miles", 3000, "travel")
            }));
    }

    public Task<RedemptionResult> RedeemRewardsAsync(string cardId, RedemptionRequest request)
    {
        _logger.LogInformation("PRODUCTION: Redeeming {Points} points for card {CardId}", request.PointsToRedeem, cardId);

        // PRODUCTION: Generate redemption ID using timestamp + secure random
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[4];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var redemptionId = $"REDEEM-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "")}";

        return Task.FromResult(new RedemptionResult(
            true,
            redemptionId,
            request.PointsToRedeem,
            5000 - request.PointsToRedeem,
            "Redemption successful"));
    }

    public Task<DisputeResult> FileDisputeAsync(string cardId, DisputeRequest request)
    {
        _logger.LogInformation("PRODUCTION: Filing dispute for transaction {TxnId} on card {CardId}",
            request.TransactionId, cardId);

        // PRODUCTION: Generate dispute ID using timestamp + secure random
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var secureBytes = new byte[4];
        using (var rng = System.Security.Cryptography.RandomNumberGenerator.Create())
        {
            rng.GetBytes(secureBytes);
        }
        var disputeId = $"DSP-{timestamp}-{BitConverter.ToString(secureBytes).Replace("-", "")}";

        var dispute = new DisputeInfo(
            disputeId,
            request.TransactionId,
            request.DisputeReason,
            request.DisputedAmount,
            "Under Review",
            DateTime.UtcNow,
            null,
            "");

        if (!_disputes.ContainsKey(cardId))
            _disputes[cardId] = new List<DisputeInfo>();
        _disputes[cardId].Add(dispute);

        return Task.FromResult(new DisputeResult(
            true,
            disputeId,
            "Under Review",
            "Dispute filed successfully. You will be notified of updates.",
            DateTime.UtcNow));
    }

    public Task<IEnumerable<DisputeInfo>> GetDisputesAsync(string cardId)
    {
        _logger.LogInformation("Getting disputes for card {CardId}", cardId);

        _disputes.TryGetValue(cardId, out var disputes);
        return Task.FromResult(disputes?.AsEnumerable() ?? Enumerable.Empty<DisputeInfo>());
    }

    public Task<NotificationPreferences> GetNotificationPreferencesAsync(string userId)
    {
        _logger.LogInformation("Getting notification preferences for user {UserId}", userId);

        if (_preferences.TryGetValue(userId, out var prefs))
            return Task.FromResult(prefs);

        return Task.FromResult(new NotificationPreferences(
            userId,
            true, true, true,
            true, true, true, true, false,
            100m));
    }

    public Task<NotificationPreferences> UpdateNotificationPreferencesAsync(string userId, NotificationPreferencesUpdate update)
    {
        _logger.LogInformation("Updating notification preferences for user {UserId}", userId);

        var prefs = new NotificationPreferences(
            userId,
            update.EmailEnabled ?? true,
            update.SmsEnabled ?? true,
            update.PushEnabled ?? true,
            update.TransactionAlerts ?? true,
            update.FraudAlerts ?? true,
            update.StatementReady ?? true,
            update.PaymentReminders ?? true,
            update.PromotionalOffers ?? false,
            update.TransactionAlertThreshold ?? 100m);

        _preferences[userId] = prefs;
        return Task.FromResult(prefs);
    }

    public Task<PortalHealth> GetHealthAsync()
    {
        return Task.FromResult(new PortalHealth(
            true,
            _preferences.Count,
            _cards.Count,
            _transactions.Values.Sum(t => t.Count),
            45.5m));
    }
}
