using KoreVirtualCardManager.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreVirtualCardManager.Module.Services;

public class VirtualCardService : IVirtualCardService
{
    private readonly ILogger<VirtualCardService> _logger;
    private readonly Dictionary<string, VirtualCard> _cards = new();

    public VirtualCardService(ILogger<VirtualCardService> logger)
    {
        _logger = logger;
    }

    public async Task<CreateVirtualCardResponse> CreateVirtualCardAsync(CreateVirtualCardRequest request, CancellationToken cancellationToken = default)
    {
        try
        {
            var card = new VirtualCard
            {
                CardId = Guid.NewGuid().ToString(),
                UserId = request.UserId,
                CardNumber = GenerateCardNumber(),
                CVV = GenerateCVV(),
                ExpiryDate = GenerateExpiryDate(),
                CardType = request.CardType,
                Status = CardStatus.Active,
                SpendingLimit = request.SpendingLimit,
                AvailableBalance = request.SpendingLimit,
                Currency = request.Currency,
                CreatedAt = DateTime.UtcNow,
                ExpiresAt = request.ExpiryHours.HasValue ? DateTime.UtcNow.AddHours(request.ExpiryHours.Value) : null,
                AllowedMerchants = request.AllowedMerchants ?? new List<string>(),
                Metadata = request.Metadata ?? new Dictionary<string, string>()
            };

            _cards[card.CardId] = card;

            _logger.LogInformation("Created virtual card {CardId} for user {UserId}", card.CardId, request.UserId);

            return new CreateVirtualCardResponse
            {
                Success = true,
                Card = card,
                Message = "Virtual card created successfully"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating virtual card for user {UserId}", request.UserId);
            return new CreateVirtualCardResponse
            {
                Success = false,
                Message = ex.Message
            };
        }
    }

    public Task<VirtualCard?> GetVirtualCardAsync(string cardId, CancellationToken cancellationToken = default)
    {
        _cards.TryGetValue(cardId, out var card);
        return Task.FromResult(card);
    }

    public Task<List<VirtualCard>> GetUserCardsAsync(string userId, CancellationToken cancellationToken = default)
    {
        var userCards = _cards.Values.Where(c => c.UserId == userId).ToList();
        return Task.FromResult(userCards);
    }

    public async Task<bool> SuspendCardAsync(string cardId, CancellationToken cancellationToken = default)
    {
        if (_cards.TryGetValue(cardId, out var card))
        {
            card.Status = CardStatus.Suspended;
            _logger.LogInformation("Suspended card {CardId}", cardId);
            return true;
        }
        return false;
    }

    public async Task<bool> ActivateCardAsync(string cardId, CancellationToken cancellationToken = default)
    {
        if (_cards.TryGetValue(cardId, out var card))
        {
            card.Status = CardStatus.Active;
            _logger.LogInformation("Activated card {CardId}", cardId);
            return true;
        }
        return false;
    }

    public async Task<bool> CancelCardAsync(string cardId, CancellationToken cancellationToken = default)
    {
        if (_cards.TryGetValue(cardId, out var card))
        {
            card.Status = CardStatus.Cancelled;
            _logger.LogInformation("Cancelled card {CardId}", cardId);
            return true;
        }
        return false;
    }

    public async Task<bool> UpdateSpendingLimitAsync(string cardId, decimal newLimit, CancellationToken cancellationToken = default)
    {
        if (_cards.TryGetValue(cardId, out var card))
        {
            card.SpendingLimit = newLimit;
            _logger.LogInformation("Updated spending limit for card {CardId} to {Limit}", cardId, newLimit);
            return true;
        }
        return false;
    }

    private string GenerateCardNumber()
    {
        return $"4{Random.Shared.NextInt64(100000000000000, 999999999999999)}";
    }

    private string GenerateCVV()
    {
        return Random.Shared.Next(100, 999).ToString();
    }

    private string GenerateExpiryDate()
    {
        var expiry = DateTime.UtcNow.AddYears(3);
        return $"{expiry.Month:D2}/{expiry.Year % 100:D2}";
    }
}
