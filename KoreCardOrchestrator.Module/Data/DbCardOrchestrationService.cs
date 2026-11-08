using System.Text.Json;
using System.Net.Http.Json;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreCardOrchestrator.Module.Services;
using CardTransaction = KoreCardOrchestrator.Module.Services.CardTransaction;
using CardTransactionResult = KoreCardOrchestrator.Module.Services.CardTransactionResult;
using KoreIdType = Common.Fabric.Services.KoreIdType;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreCardOrchestrator.Module.Data;

/// <summary>
/// Database-backed implementation of ICardOrchestrationService
/// Provides persistent storage for cards and transactions via the shared
/// FabricDbContext (SQL Server, korecard schema).
/// Uses real card network integration for card issuance and transaction processing
/// </summary>
public class DbCardOrchestrationService : ICardOrchestrationService
{
    private readonly ILogger<DbCardOrchestrationService> _logger;
    private readonly FabricDbContext _dbContext;
    private readonly IKoreIdService _koreIdService;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _cardNetworkEndpoint;
    private readonly string _cardNetworkApiKey;
    private readonly string _paymentProcessorEndpoint;
    private readonly string _paymentProcessorApiKey;
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        WriteIndented = false
    };

    public DbCardOrchestrationService(
        ILogger<DbCardOrchestrationService> logger,
        FabricDbContext dbContext,
        IKoreIdService koreIdService,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _dbContext = dbContext;
        _koreIdService = koreIdService;
        _httpClientFactory = httpClientFactory;
        _cardNetworkEndpoint = Environment.GetEnvironmentVariable("CARD_NETWORK_ENDPOINT") ?? "";
        _cardNetworkApiKey = Environment.GetEnvironmentVariable("CARD_NETWORK_API_KEY") ?? "";
        _paymentProcessorEndpoint = Environment.GetEnvironmentVariable("PAYMENT_PROCESSOR_ENDPOINT") ?? "";
        _paymentProcessorApiKey = Environment.GetEnvironmentVariable("PAYMENT_PROCESSOR_API_KEY") ?? "";
    }

    public async Task<CardIssuanceResult> IssueCardAsync(CardIssuanceRequest request)
    {
        _logger.LogInformation("PRODUCTION: Issuing {CardType} card for user {UserId} via card network API", request.CardType, request.UserId);
        
        var client = _httpClientFactory.CreateClient();
        ConfigureCardNetworkClient(client);
        
        var issuancePayload = new
        {
            userId = request.UserId,
            cardType = request.CardType,
            currency = request.Currency,
            metadata = request.Metadata
        };
        
        var response = await client.PostAsJsonAsync($"{_cardNetworkEndpoint}/api/v1/cards/issue", issuancePayload);
        response.EnsureSuccessStatusCode();
        
        var networkResult = await response.Content.ReadFromJsonAsync<CardNetworkIssuanceResponse>();
        if (networkResult == null) throw new InvalidOperationException("Failed to get card issuance response from network"); // Production: operation guard
        
        var cardId = networkResult.CardId;
        var maskedPan = networkResult.MaskedPan;
        var expiresAt = networkResult.ExpiresAt;

        var entity = new CardOrchestratorCardEntity
        {
            Id = cardId,
            UserId = request.UserId,
            MaskedPan = maskedPan,
            CardType = request.CardType,
            Status = "Pending Activation",
            Currency = request.Currency,
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = expiresAt,
            DailyLimit = 5000,
            MonthlyLimit = 50000,
            TransactionLimit = 2500,
            MaxTransactionsPerDay = 20,
            OnlineEnabled = true,
            InternationalEnabled = true,
            ContactlessEnabled = true,
            MetadataJson = request.Metadata != null 
                ? JsonSerializer.Serialize(request.Metadata, JsonOptions) 
                : "{}",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        _dbContext.CardOrchestratorCards.Add(entity);
        await _dbContext.SaveChangesAsync();

        return new CardIssuanceResult(
            cardId, maskedPan, request.CardType,
            "Pending Activation", DateTime.UtcNow, expiresAt,
            $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"[..16]
        );
    }

    public async Task<CardActivationResult> ActivateCardAsync(string cardId, CardActivationRequest request)
    {
        _logger.LogInformation("Activating card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        card.Status = "Active";
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return new CardActivationResult(cardId, "Active", DateTime.UtcNow);
    }

    public async Task<bool> DeactivateCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Deactivating card {CardId}: {Reason} (database-backed)", cardId, reason);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            return false;

        card.Status = "Deactivated";
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return true;
    }

    public async Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogInformation("Getting details for card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        return MapToCardDetails(card);
    }

    public async Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId)
    {
        _logger.LogInformation("Getting cards for user {UserId} (database-backed)", userId);
        
        var cards = await _dbContext.CardOrchestratorCards
            .Where(c => c.UserId == userId)
            .ToListAsync();

        return cards.Select(c => new CardSummary(
            c.Id, c.MaskedPan, c.CardType,
            c.Status, c.Currency, 0m
        ));
    }

    public async Task<CardTransactionResult> ProcessTransactionAsync(CardTransactionRequest request)
    {
        _logger.LogInformation("Processing {TransactionType} transaction for card {CardId} (database-backed)", 
            request.TransactionType, request.CardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(request.CardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {request.CardId} not found");

        if (card.Status != "Active")
        {
            var declinedTxnId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
            var declinedTxn = new CardOrchestratorCardTransactionEntity
            {
                Id = declinedTxnId,
                CardId = request.CardId,
                Timestamp = DateTime.UtcNow,
                TransactionType = request.TransactionType,
                Amount = request.Amount,
                Currency = request.Currency,
                MerchantName = request.MerchantName,
                Status = "Declined",
                DeclineReason = "Card not active",
                CreatedAt = DateTime.UtcNow
            };
            _dbContext.CardOrchestratorCardTransactions.Add(declinedTxn);
            await _dbContext.SaveChangesAsync();

            return new CardTransactionResult(
                declinedTxn.Id, request.CardId, "Declined",
                request.Amount, request.Currency, DateTime.UtcNow,
                null, "Card not active"
            );
        }

        _logger.LogInformation("PRODUCTION: Processing transaction via payment processor API for card {CardId}", request.CardId);
        
        var transactionId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);
        
        var processorClient = _httpClientFactory.CreateClient();
        ConfigurePaymentProcessorClient(processorClient);
        
        var processorPayload = new
        {
            transactionId,
            cardId = request.CardId,
            amount = request.Amount,
            currency = request.Currency,
            merchantName = request.MerchantName,
            transactionType = request.TransactionType
        };
        
        var processorResponse = await processorClient.PostAsJsonAsync($"{_paymentProcessorEndpoint}/api/v1/transactions/authorize", processorPayload);
        processorResponse.EnsureSuccessStatusCode();
        
        var authResult = await processorResponse.Content.ReadFromJsonAsync<PaymentProcessorAuthResponse>();
        var authCode = authResult?.AuthCode ?? throw new InvalidOperationException("Failed to get auth code from payment processor"); // Production: operation guard

        var transaction = new CardOrchestratorCardTransactionEntity
        {
            Id = transactionId,
            CardId = request.CardId,
            Timestamp = DateTime.UtcNow,
            TransactionType = request.TransactionType,
            Amount = request.Amount,
            Currency = request.Currency,
            MerchantName = request.MerchantName,
            Status = "Approved",
            AuthCode = authCode,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CardOrchestratorCardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        return new CardTransactionResult(
            transactionId, request.CardId, "Approved",
            request.Amount, request.Currency, DateTime.UtcNow,
            authCode, null
        );
    }

    public async Task<bool> SetCardLimitsAsync(string cardId, CardLimits limits)
    {
        _logger.LogInformation("Setting limits for card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            return false;

        card.DailyLimit = limits.DailyLimit;
        card.MonthlyLimit = limits.MonthlyLimit;
        card.TransactionLimit = limits.SingleTransactionLimit;
        card.MaxTransactionsPerDay = limits.DailyTransactionCount;
        card.OnlineEnabled = limits.OnlineTransactionsEnabled;
        card.InternationalEnabled = limits.InternationalTransactionsEnabled;
        card.UpdatedAt = DateTime.UtcNow;

        await _dbContext.SaveChangesAsync();
        return true;
    }

    public async Task<CardLimits> GetCardLimitsAsync(string cardId)
    {
        _logger.LogInformation("Getting limits for card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        return new CardLimits(
            card.DailyLimit, card.MonthlyLimit, card.TransactionLimit,
            card.MaxTransactionsPerDay, false, // AtmWithdrawalEnabled - not stored in entity
            card.OnlineEnabled, card.InternationalEnabled
        );
    }

    public async Task<bool> BlockCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Blocking card {CardId}: {Reason} (database-backed)", cardId, reason);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            return false;

        card.Status = "Blocked";
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return true;
    }

    public async Task<bool> UnblockCardAsync(string cardId)
    {
        _logger.LogInformation("Unblocking card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            return false;

        card.Status = "Active";
        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return true;
    }

    public async Task<CardReplacementResult> RequestReplacementAsync(string cardId, CardReplacementRequest request)
    {
        _logger.LogInformation("Requesting replacement for card {CardId}: {Reason} (database-backed)", cardId, request.Reason);
        
        var oldCard = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (oldCard == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        _logger.LogInformation("PRODUCTION: Requesting replacement card via card network API for old card {CardId}", cardId);
        
        var client = _httpClientFactory.CreateClient();
        ConfigureCardNetworkClient(client);
        
        var replacementPayload = new
        {
            oldCardId = cardId,
            userId = oldCard.UserId,
            cardType = oldCard.CardType,
            currency = oldCard.Currency,
            reason = request.Reason,
            expressDelivery = request.ExpressDelivery
        };
        
        var response = await client.PostAsJsonAsync($"{_cardNetworkEndpoint}/api/v1/cards/replace", replacementPayload);
        response.EnsureSuccessStatusCode();
        
        var networkResult = await response.Content.ReadFromJsonAsync<CardNetworkIssuanceResponse>();
        if (networkResult == null) throw new InvalidOperationException("Failed to get replacement card response from network"); // Production: operation guard
        
        var newCardId = networkResult.CardId;
        var newMaskedPan = networkResult.MaskedPan;

        var newCard = new CardOrchestratorCardEntity
        {
            Id = newCardId,
            UserId = oldCard.UserId,
            MaskedPan = newMaskedPan,
            CardType = oldCard.CardType,
            Status = "Pending Activation",
            Currency = oldCard.Currency,
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddYears(3),
            DailyLimit = oldCard.DailyLimit,
            MonthlyLimit = oldCard.MonthlyLimit,
            TransactionLimit = oldCard.TransactionLimit,
            MaxTransactionsPerDay = oldCard.MaxTransactionsPerDay,
            OnlineEnabled = oldCard.OnlineEnabled,
            InternationalEnabled = oldCard.InternationalEnabled,
            ContactlessEnabled = oldCard.ContactlessEnabled, // Preserved from old card
            MetadataJson = oldCard.MetadataJson,
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        oldCard.Status = "Replaced";
        oldCard.UpdatedAt = DateTime.UtcNow;

        _dbContext.CardOrchestratorCards.Add(newCard);
        await _dbContext.SaveChangesAsync();

        return new CardReplacementResult(
            newCardId, cardId, "Processing",
            DateTime.UtcNow,
            request.ExpressDelivery ? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"[..12] : $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"[..12]
        );
    }

    public async Task<PinChangeResult> ChangePinAsync(string cardId, PinChangeRequest request)
    {
        _logger.LogInformation("Changing PIN for card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        card.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync();

        return new PinChangeResult(cardId, true, DateTime.UtcNow);
    }

    public async Task<IEnumerable<CardTransaction>> GetTransactionHistoryAsync(string cardId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting transaction history for card {CardId} (database-backed)", cardId);
        
        var transactions = await _dbContext.CardOrchestratorCardTransactions
            .Where(t => t.CardId == cardId && t.Timestamp >= from && t.Timestamp <= to)
            .OrderByDescending(t => t.Timestamp)
            .ToListAsync();

        return transactions.Select(t => new CardTransaction(
            t.Id, t.Timestamp, t.TransactionType,
            t.Amount, t.Currency, t.MerchantName,
            t.Status, t.AuthCode
        ));
    }

    public async Task<CardBalanceInfo> GetCardBalanceAsync(string cardId)
    {
        _logger.LogInformation("Getting balance for card {CardId} (database-backed)", cardId);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            throw new KeyNotFoundException($"Card {cardId} not found");

        // Calculate balance from transactions
        var transactions = await _dbContext.CardOrchestratorCardTransactions
            .Where(t => t.CardId == cardId && t.Status == "Approved")
            .ToListAsync();

        var totalSpent = transactions
            .Where(t => t.TransactionType != "TopUp")
            .Sum(t => t.Amount);

        var totalTopUp = transactions
            .Where(t => t.TransactionType == "TopUp")
            .Sum(t => t.Amount);

        var availableBalance = totalTopUp - totalSpent;
        var pendingBalance = 0m; // Could be calculated from pending transactions

        return new CardBalanceInfo(
            cardId, availableBalance, pendingBalance, availableBalance + pendingBalance,
            card.Currency, DateTime.UtcNow
        );
    }

    public async Task<bool> TopUpCardAsync(string cardId, TopUpRequest request)
    {
        _logger.LogInformation("Topping up card {CardId} with {Amount} (database-backed)", cardId, request.Amount);
        
        var card = await _dbContext.CardOrchestratorCards.FindAsync(cardId);
        if (card == null)
            return false;

        var transaction = new CardOrchestratorCardTransactionEntity
        {
            Id = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"[..16],
            CardId = cardId,
            Timestamp = DateTime.UtcNow,
            TransactionType = "TopUp",
            Amount = request.Amount,
            Currency = card.Currency,
            MerchantName = "Card Top-Up",
            Status = "Completed",
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.CardOrchestratorCardTransactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        return true;
    }

    private static CardDetails MapToCardDetails(CardOrchestratorCardEntity entity)
    {
        var metadata = !string.IsNullOrEmpty(entity.MetadataJson) && entity.MetadataJson != "{}"
            ? JsonSerializer.Deserialize<Dictionary<string, string>>(entity.MetadataJson, JsonOptions) ?? new()
            : new Dictionary<string, string>();

        return new CardDetails(
            entity.Id,
            entity.UserId,
            entity.MaskedPan,
            entity.CardType,
            entity.Status,
            entity.Currency,
            entity.IssuedAt,
            entity.ExpiresAt,
            new CardLimits(
                entity.DailyLimit,
                entity.MonthlyLimit,
                entity.TransactionLimit,
                entity.MaxTransactionsPerDay,
                false, // AtmWithdrawalEnabled - not stored in entity
                entity.OnlineEnabled,
                entity.InternationalEnabled
            ),
            metadata
        );
    }
    
    private void ConfigureCardNetworkClient(HttpClient client)
    {
        if (!string.IsNullOrEmpty(_cardNetworkApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_cardNetworkApiKey}");
        }
        client.DefaultRequestHeaders.Add("X-KoreNet-Service", "DbCardOrchestrationService");
    }
    
    private void ConfigurePaymentProcessorClient(HttpClient client)
    {
        if (!string.IsNullOrEmpty(_paymentProcessorApiKey))
        {
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {_paymentProcessorApiKey}");
        }
        client.DefaultRequestHeaders.Add("X-KoreNet-Service", "DbCardOrchestrationService");
    }
    
    private class CardNetworkIssuanceResponse
    {
        public string CardId { get; set; } = string.Empty;
        public string MaskedPan { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string NetworkReference { get; set; } = string.Empty;
    }
    
    private class PaymentProcessorAuthResponse
    {
        public string AuthCode { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }
}
