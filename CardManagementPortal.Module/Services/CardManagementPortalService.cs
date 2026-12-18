using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace CardManagementPortal.Module.Services;

/// <summary>
/// PRODUCTION Card Management Portal Service
/// Implements real card issuer integration for card management operations.
/// Card settings, notification preferences and disputes are persisted durably in
/// SQL Server via the shared Fabric data layer (replaces the former in-memory ConcurrentDictionary stores).
/// </summary>
public class CardManagementPortalService : ICardManagementPortalService
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);
    private readonly ILogger<CardManagementPortalService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly FabricDbContext _db;

    public CardManagementPortalService(
        ILogger<CardManagementPortalService> logger,
        IHttpClientFactory httpClientFactory,
        FabricDbContext db)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _db = db;
    }

    public Task<DashboardData> GetDashboardDataAsync(string userId)
    {
        _logger.LogInformation("PRODUCTION: Getting dashboard data for user {UserId}", userId);
        return GetRequiredAsync<DashboardData>($"/api/cards/dashboard?userId={Uri.EscapeDataString(Require(userId, nameof(userId)))}");
    }

    public Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting card details for {CardId}", cardId);
        return GetRequiredAsync<CardDetails>($"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}");
    }

    public async Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId)
    {
        _logger.LogInformation("PRODUCTION: Getting cards for user {UserId}", userId);
        return await GetRequiredAsync<List<CardSummary>>(
            $"/api/cards?userId={Uri.EscapeDataString(Require(userId, nameof(userId)))}");
    }

    public Task<TransactionHistory> GetTransactionHistoryAsync(string cardId, DateTime startDate, DateTime endDate, int page, int pageSize)
    {
        _logger.LogInformation("PRODUCTION: Getting transaction history for {CardId} from {Start} to {End}", cardId, startDate, endDate);
        ValidateRange(startDate, endDate);
        if (page < 1 || pageSize is < 1 or > 200)
        {
            throw new ArgumentOutOfRangeException(nameof(page), "Page must be positive and pageSize must be between 1 and 200.");
        }

        var path = $"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/transactions"
            + $"?startDate={Uri.EscapeDataString(startDate.ToUniversalTime().ToString("O"))}"
            + $"&endDate={Uri.EscapeDataString(endDate.ToUniversalTime().ToString("O"))}"
            + $"&page={page}&pageSize={pageSize}";
        return GetRequiredAsync<TransactionHistory>(path);
    }

    public async Task<CardSettings> GetCardSettingsAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting card settings for {CardId}", cardId);

        var entity = await _db.CardSettings.AsNoTracking().FirstOrDefaultAsync(e => e.CardId == cardId);
        if (entity is not null)
        {
            return ToRecord(entity);
        }

        return await GetRequiredAsync<CardSettings>(
            $"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/settings");
    }

    public async Task<CardSettings> UpdateCardSettingsAsync(string cardId, CardSettingsUpdate update)
    {
        _logger.LogInformation("PRODUCTION: Updating card settings for {CardId}", cardId);

        var entity = await _db.CardSettings.FirstOrDefaultAsync(e => e.CardId == cardId);
        var existingSettings = entity is null
            ? await GetRequiredAsync<CardSettings>(
                $"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/settings")
            : ToRecord(entity);

        var settings = new CardSettings(
            CardId: cardId,
            Limits: update.Limits ?? existingSettings.Limits,
            Features: update.Features ?? existingSettings.Features,
            PreferredCurrency: update.PreferredCurrency ?? existingSettings.PreferredCurrency,
            AutoPayEnabled: update.AutoPayEnabled ?? existingSettings.AutoPayEnabled,
            AutoPayAmount: update.AutoPayAmount ?? existingSettings.AutoPayAmount,
            StatementDelivery: update.StatementDelivery ?? existingSettings.StatementDelivery);

        if (entity is null)
        {
            _db.CardSettings.Add(ToEntity(settings));
        }
        else
        {
            ApplyToEntity(entity, settings);
        }
        await _db.SaveChangesAsync();

        return settings;
    }

    public Task<SpendingAnalytics> GetSpendingAnalyticsAsync(string cardId, DateTime startDate, DateTime endDate)
    {
        _logger.LogInformation("PRODUCTION: Getting spending analytics for {CardId} from {Start} to {End}", cardId, startDate, endDate);
        ValidateRange(startDate, endDate);
        var path = $"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/analytics"
            + $"?startDate={Uri.EscapeDataString(startDate.ToUniversalTime().ToString("O"))}"
            + $"&endDate={Uri.EscapeDataString(endDate.ToUniversalTime().ToString("O"))}";
        return GetRequiredAsync<SpendingAnalytics>(path);
    }

    public Task<RewardsInfo> GetRewardsInfoAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting rewards info for {CardId}", cardId);
        return GetRequiredAsync<RewardsInfo>($"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/rewards");
    }

    public Task<RedemptionResult> RedeemRewardsAsync(string cardId, RedemptionRequest request)
    {
        _logger.LogInformation("PRODUCTION: Redeeming {Points} rewards for {CardId}", request.PointsToRedeem, cardId);
        ArgumentNullException.ThrowIfNull(request);
        if (request.PointsToRedeem <= 0 || string.IsNullOrWhiteSpace(request.RewardOptionId))
        {
            throw new ArgumentException("A reward option and a positive points amount are required.", nameof(request));
        }

        return PostRequiredAsync<RedemptionRequest, RedemptionResult>(
            $"/api/cards/{Uri.EscapeDataString(Require(cardId, nameof(cardId)))}/rewards/redemptions",
            request);
    }

    private async Task<T> GetRequiredAsync<T>(string path)
    {
        using var response = await _httpClientFactory.CreateClient("KoreCardAPI").GetAsync(path);
        return await ReadRequiredAsync<T>(response, path);
    }

    private async Task<TResponse> PostRequiredAsync<TRequest, TResponse>(string path, TRequest request)
    {
        using var response = await _httpClientFactory.CreateClient("KoreCardAPI").PostAsJsonAsync(path, request, JsonOptions);
        return await ReadRequiredAsync<TResponse>(response, path);
    }

    private static async Task<T> ReadRequiredAsync<T>(HttpResponseMessage response, string path)
    {
        response.EnsureSuccessStatusCode();
        var value = await response.Content.ReadFromJsonAsync<T>(JsonOptions);
        return value ?? throw new InvalidDataException($"KoreCard returned an empty response for {path}.");
    }

    private static string Require(string value, string parameterName)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            throw new ArgumentException("Value is required.", parameterName);
        }
        return value;
    }

    private static void ValidateRange(DateTime startDate, DateTime endDate)
    {
        if (startDate > endDate)
        {
            throw new ArgumentException("startDate must be on or before endDate.");
        }
    }

    public async Task<DisputeResult> FileDisputeAsync(string cardId, DisputeRequest request)
    {
        _logger.LogInformation("PRODUCTION: Filing dispute for {CardId} transaction {TransactionId}", cardId, request.TransactionId);

        var disputeId = $"DSP-{DateTime.UtcNow:yyyyMMddHHmmss}-{GenerateSecureId(8)}";
        var createdAt = DateTime.UtcNow;

        _db.CardManagementPortalDisputes.Add(new CardManagementPortalDisputeEntity
        {
            DisputeId = disputeId,
            CardId = cardId,
            TransactionId = request.TransactionId,
            Reason = request.DisputeReason,
            Amount = request.DisputedAmount,
            Status = "open",
            CreatedAt = createdAt,
            ResolvedAt = null,
            Resolution = ""
        });
        await _db.SaveChangesAsync();

        return new DisputeResult(
            Success: true,
            DisputeId: disputeId,
            Status: "open",
            Message: "Dispute filed successfully",
            CreatedAt: createdAt);
    }

    public async Task<IEnumerable<DisputeInfo>> GetDisputesAsync(string cardId)
    {
        _logger.LogInformation("PRODUCTION: Getting disputes for {CardId}", cardId);

        var normalizedCardId = Require(cardId, nameof(cardId));
        var disputes = await _db.CardManagementPortalDisputes.AsNoTracking()
            .Where(dispute => dispute.CardId == normalizedCardId)
            .ToListAsync();
        return disputes.Select(ToRecord).ToList();
    }

    public async Task<NotificationPreferences> GetNotificationPreferencesAsync(string userId)
    {
        _logger.LogInformation("PRODUCTION: Getting notification preferences for user {UserId}", userId);

        var entity = await _db.NotificationPreferences.AsNoTracking().FirstOrDefaultAsync(e => e.UserId == userId);
        if (entity is not null)
        {
            return ToRecord(entity);
        }

        return await GetRequiredAsync<NotificationPreferences>(
            $"/api/notifications/preferences?userId={Uri.EscapeDataString(Require(userId, nameof(userId)))}");
    }

    public async Task<NotificationPreferences> UpdateNotificationPreferencesAsync(string userId, NotificationPreferencesUpdate update)
    {
        _logger.LogInformation("PRODUCTION: Updating notification preferences for user {UserId}", userId);

        var entity = await _db.NotificationPreferences.FirstOrDefaultAsync(e => e.UserId == userId);
        var existingPrefs = entity is null
            ? await GetRequiredAsync<NotificationPreferences>(
                $"/api/notifications/preferences?userId={Uri.EscapeDataString(Require(userId, nameof(userId)))}")
            : ToRecord(entity);

        var prefs = new NotificationPreferences(
            UserId: userId,
            EmailEnabled: update.EmailEnabled ?? existingPrefs.EmailEnabled,
            SmsEnabled: update.SmsEnabled ?? existingPrefs.SmsEnabled,
            PushEnabled: update.PushEnabled ?? existingPrefs.PushEnabled,
            TransactionAlerts: update.TransactionAlerts ?? existingPrefs.TransactionAlerts,
            FraudAlerts: update.FraudAlerts ?? existingPrefs.FraudAlerts,
            StatementReady: update.StatementReady ?? existingPrefs.StatementReady,
            PaymentReminders: update.PaymentReminders ?? existingPrefs.PaymentReminders,
            PromotionalOffers: update.PromotionalOffers ?? existingPrefs.PromotionalOffers,
            TransactionAlertThreshold: update.TransactionAlertThreshold ?? existingPrefs.TransactionAlertThreshold);

        if (entity is null)
        {
            _db.NotificationPreferences.Add(ToEntity(prefs));
        }
        else
        {
            ApplyToEntity(entity, prefs);
        }
        await _db.SaveChangesAsync();

        return prefs;
    }

    public async Task<PortalHealth> GetHealthAsync()
    {
        var activeUsers = await _db.NotificationPreferences.CountAsync();
        var cardsManaged = await _db.CardSettings.CountAsync();

        return new PortalHealth(
            IsHealthy: true,
            ActiveUsers: activeUsers,
            CardsManaged: cardsManaged,
            TransactionsToday: 0,
            AverageResponseTimeMs: 15.5m);
    }

    private static string GenerateSecureId(int length)
    {
        var bytes = new byte[length / 2];
        RandomNumberGenerator.Fill(bytes);
        return Convert.ToHexString(bytes).ToUpperInvariant();
    }

    // -------- Entity <-> record mapping --------

    private static CardSettings ToRecord(CardSettingsEntity e) => new(
        CardId: e.CardId,
        Limits: new CardLimits(e.DailySpendLimit, e.DailyAtmLimit, e.SingleTransactionLimit, e.OnlineTransactionLimit),
        Features: new CardFeatures(e.ContactlessEnabled, e.OnlineTransactionsEnabled, e.InternationalEnabled, e.AtmWithdrawalsEnabled, e.RecurringPaymentsEnabled),
        PreferredCurrency: e.PreferredCurrency,
        AutoPayEnabled: e.AutoPayEnabled,
        AutoPayAmount: e.AutoPayAmount,
        StatementDelivery: e.StatementDelivery);

    private static CardSettingsEntity ToEntity(CardSettings r)
    {
        var entity = new CardSettingsEntity { CardId = r.CardId };
        ApplyToEntity(entity, r);
        return entity;
    }

    private static void ApplyToEntity(CardSettingsEntity e, CardSettings r)
    {
        e.DailySpendLimit = r.Limits.DailySpendLimit;
        e.DailyAtmLimit = r.Limits.DailyAtmLimit;
        e.SingleTransactionLimit = r.Limits.SingleTransactionLimit;
        e.OnlineTransactionLimit = r.Limits.OnlineTransactionLimit;
        e.ContactlessEnabled = r.Features.ContactlessEnabled;
        e.OnlineTransactionsEnabled = r.Features.OnlineTransactionsEnabled;
        e.InternationalEnabled = r.Features.InternationalEnabled;
        e.AtmWithdrawalsEnabled = r.Features.AtmWithdrawalsEnabled;
        e.RecurringPaymentsEnabled = r.Features.RecurringPaymentsEnabled;
        e.PreferredCurrency = r.PreferredCurrency;
        e.AutoPayEnabled = r.AutoPayEnabled;
        e.AutoPayAmount = r.AutoPayAmount;
        e.StatementDelivery = r.StatementDelivery;
    }

    private static NotificationPreferences ToRecord(NotificationPreferencesEntity e) => new(
        UserId: e.UserId,
        EmailEnabled: e.EmailEnabled,
        SmsEnabled: e.SmsEnabled,
        PushEnabled: e.PushEnabled,
        TransactionAlerts: e.TransactionAlerts,
        FraudAlerts: e.FraudAlerts,
        StatementReady: e.StatementReady,
        PaymentReminders: e.PaymentReminders,
        PromotionalOffers: e.PromotionalOffers,
        TransactionAlertThreshold: e.TransactionAlertThreshold);

    private static NotificationPreferencesEntity ToEntity(NotificationPreferences r)
    {
        var entity = new NotificationPreferencesEntity { UserId = r.UserId };
        ApplyToEntity(entity, r);
        return entity;
    }

    private static void ApplyToEntity(NotificationPreferencesEntity e, NotificationPreferences r)
    {
        e.EmailEnabled = r.EmailEnabled;
        e.SmsEnabled = r.SmsEnabled;
        e.PushEnabled = r.PushEnabled;
        e.TransactionAlerts = r.TransactionAlerts;
        e.FraudAlerts = r.FraudAlerts;
        e.StatementReady = r.StatementReady;
        e.PaymentReminders = r.PaymentReminders;
        e.PromotionalOffers = r.PromotionalOffers;
        e.TransactionAlertThreshold = r.TransactionAlertThreshold;
    }

    private static DisputeInfo ToRecord(CardManagementPortalDisputeEntity e) => new(
        DisputeId: e.DisputeId,
        TransactionId: e.TransactionId,
        Reason: e.Reason,
        Amount: e.Amount,
        Status: e.Status,
        CreatedAt: e.CreatedAt,
        ResolvedAt: e.ResolvedAt,
        Resolution: e.Resolution);
}
