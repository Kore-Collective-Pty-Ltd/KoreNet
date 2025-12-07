using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;

namespace KoreCardOrchestrator.Module.Services;

public class CardOrchestrationService : ICardOrchestrationService
{
    private readonly ILogger<CardOrchestrationService> _logger;
    private readonly ConcurrentDictionary<string, CardDetails> _cards = new();
    private readonly ConcurrentDictionary<string, List<CardTransaction>> _transactions = new();

    public CardOrchestrationService(ILogger<CardOrchestrationService> logger)
    {
        _logger = logger;
    }

    public Task<CardIssuanceResult> IssueCardAsync(CardIssuanceRequest request)
    {
        _logger.LogInformation("Issuing {CardType} card for user {UserId}", request.CardType, request.UserId);
        
        var cardId = $"CARD-{Guid.NewGuid():N}".Substring(0, 20);
        var maskedPan = $"****-****-****-{new Random().Next(1000, 9999)}";
        var expiresAt = DateTime.UtcNow.AddYears(3);

        var card = new CardDetails(
            cardId, request.UserId, maskedPan, request.CardType,
            "Pending Activation", request.Currency,
            DateTime.UtcNow, expiresAt,
            new CardLimits(5000, 50000, 2500, 20, true, true, true),
            request.Metadata ?? new Dictionary<string, string>()
        );

        _cards[cardId] = card;
        _transactions[cardId] = new List<CardTransaction>();

        return Task.FromResult(new CardIssuanceResult(
            cardId, maskedPan, request.CardType,
            "Pending Activation", DateTime.UtcNow, expiresAt,
            $"TRK-{Guid.NewGuid():N}".Substring(0, 16)
        ));
    }

    public Task<CardActivationResult> ActivateCardAsync(string cardId, CardActivationRequest request)
    {
        _logger.LogInformation("Activating card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            _cards[cardId] = card with { Status = "Active" };
            return Task.FromResult(new CardActivationResult(cardId, "Active", DateTime.UtcNow));
        }

        throw new KeyNotFoundException($"Card {cardId} not found");
    }

    public Task<bool> DeactivateCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Deactivating card {CardId}: {Reason}", cardId, reason);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            _cards[cardId] = card with { Status = "Deactivated" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogInformation("Getting details for card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
            return Task.FromResult(card);
        
        throw new KeyNotFoundException($"Card {cardId} not found");
    }

    public Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId)
    {
        _logger.LogInformation("Getting cards for user {UserId}", userId);
        
        var userCards = _cards.Values
            .Where(c => c.UserId == userId)
            .Select(c => new CardSummary(
                c.CardId, c.MaskedPan, c.CardType,
                c.Status, c.Currency, 0m
            ))
            .ToList();

        return Task.FromResult<IEnumerable<CardSummary>>(userCards);
    }

    public Task<CardTransactionResult> ProcessTransactionAsync(CardTransactionRequest request)
    {
        _logger.LogInformation("Processing {TransactionType} transaction for card {CardId}", request.TransactionType, request.CardId);
        
        if (!_cards.TryGetValue(request.CardId, out var card))
            throw new KeyNotFoundException($"Card {request.CardId} not found");

        if (card.Status != "Active")
        {
            return Task.FromResult(new CardTransactionResult(
                $"TXN-{Guid.NewGuid():N}".Substring(0, 16),
                request.CardId, "Declined",
                request.Amount, request.Currency, DateTime.UtcNow,
                null, "Card not active"
            ));
        }

        var transactionId = $"TXN-{Guid.NewGuid():N}".Substring(0, 16);
        var authCode = $"AUTH{new Random().Next(100000, 999999)}";

        var transaction = new CardTransaction(
            transactionId, DateTime.UtcNow, request.TransactionType,
            request.Amount, request.Currency, request.MerchantName,
            "Approved", authCode
        );

        if (_transactions.TryGetValue(request.CardId, out var txList))
            txList.Add(transaction);

        return Task.FromResult(new CardTransactionResult(
            transactionId, request.CardId, "Approved",
            request.Amount, request.Currency, DateTime.UtcNow,
            authCode, null
        ));
    }

    public Task<bool> SetCardLimitsAsync(string cardId, CardLimits limits)
    {
        _logger.LogInformation("Setting limits for card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            _cards[cardId] = card with { Limits = limits };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<CardLimits> GetCardLimitsAsync(string cardId)
    {
        _logger.LogInformation("Getting limits for card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
            return Task.FromResult(card.Limits);
        
        throw new KeyNotFoundException($"Card {cardId} not found");
    }

    public Task<bool> BlockCardAsync(string cardId, string reason)
    {
        _logger.LogInformation("Blocking card {CardId}: {Reason}", cardId, reason);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            _cards[cardId] = card with { Status = "Blocked" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<bool> UnblockCardAsync(string cardId)
    {
        _logger.LogInformation("Unblocking card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            _cards[cardId] = card with { Status = "Active" };
            return Task.FromResult(true);
        }

        return Task.FromResult(false);
    }

    public Task<CardReplacementResult> RequestReplacementAsync(string cardId, CardReplacementRequest request)
    {
        _logger.LogInformation("Requesting replacement for card {CardId}: {Reason}", cardId, request.Reason);
        
        if (!_cards.TryGetValue(cardId, out var oldCard))
            throw new KeyNotFoundException($"Card {cardId} not found");

        var newCardId = $"CARD-{Guid.NewGuid():N}".Substring(0, 20);
        var newMaskedPan = $"****-****-****-{new Random().Next(1000, 9999)}";

        var newCard = oldCard with
        {
            CardId = newCardId,
            MaskedPan = newMaskedPan,
            Status = "Pending Activation",
            IssuedAt = DateTime.UtcNow,
            ExpiresAt = DateTime.UtcNow.AddYears(3)
        };

        _cards[newCardId] = newCard;
        _cards[cardId] = oldCard with { Status = "Replaced" };
        _transactions[newCardId] = new List<CardTransaction>();

        return Task.FromResult(new CardReplacementResult(
            newCardId, cardId, "Processing",
            DateTime.UtcNow,
            request.ExpressDelivery ? $"EXP-{Guid.NewGuid():N}".Substring(0, 12) : $"STD-{Guid.NewGuid():N}".Substring(0, 12)
        ));
    }

    public Task<PinChangeResult> ChangePinAsync(string cardId, PinChangeRequest request)
    {
        _logger.LogInformation("Changing PIN for card {CardId}", cardId);
        
        if (!_cards.ContainsKey(cardId))
            throw new KeyNotFoundException($"Card {cardId} not found");

        return Task.FromResult(new PinChangeResult(cardId, true, DateTime.UtcNow));
    }

    public Task<IEnumerable<CardTransaction>> GetTransactionHistoryAsync(string cardId, DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting transaction history for card {CardId}", cardId);
        
        if (_transactions.TryGetValue(cardId, out var txList))
        {
            var filtered = txList.Where(t => t.Timestamp >= from && t.Timestamp <= to);
            return Task.FromResult<IEnumerable<CardTransaction>>(filtered);
        }

        return Task.FromResult<IEnumerable<CardTransaction>>(Enumerable.Empty<CardTransaction>());
    }

    public Task<CardBalanceInfo> GetCardBalanceAsync(string cardId)
    {
        _logger.LogInformation("Getting balance for card {CardId}", cardId);
        
        if (_cards.TryGetValue(cardId, out var card))
        {
            return Task.FromResult(new CardBalanceInfo(
                cardId, 5000m, 150m, 5150m,
                card.Currency, DateTime.UtcNow
            ));
        }

        throw new KeyNotFoundException($"Card {cardId} not found");
    }

    public Task<bool> TopUpCardAsync(string cardId, TopUpRequest request)
    {
        _logger.LogInformation("Topping up card {CardId} with {Amount}", cardId, request.Amount);
        
        if (!_cards.ContainsKey(cardId))
            return Task.FromResult(false);

        var transaction = new CardTransaction(
            $"TXN-{Guid.NewGuid():N}".Substring(0, 16),
            DateTime.UtcNow, "TopUp",
            request.Amount, "USD", "Card Top-Up",
            "Completed", null
        );

        if (_transactions.TryGetValue(cardId, out var txList))
            txList.Add(transaction);

        return Task.FromResult(true);
    }
}
