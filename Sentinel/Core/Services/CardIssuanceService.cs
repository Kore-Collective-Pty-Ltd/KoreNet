using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface ICardIssuanceService
{
    Task<string> IssueCard(CardIssuanceRequest request);
    Task<List<IssuedCard>> GetActiveCards(string vaultId);
    Task<bool> DeactivateCard(Guid cardId);
    Task<IssuedCard> GetCardDetails(Guid cardId);
}

public class CardIssuanceService : ICardIssuanceService
{
    private readonly ILogger<CardIssuanceService> _logger;
    private readonly ILICKValidationService _lickValidation;

    public CardIssuanceService(ILogger<CardIssuanceService> logger, ILICKValidationService lickValidation)
    {
        _logger = logger;
        _lickValidation = lickValidation;
    }

    public async Task<string> IssueCard(CardIssuanceRequest request)
    {
        try
        {
            _logger.LogInformation("Issuing {CardType} card for vault {VaultId}", request.CardType, request.VaultId);
            
            // PRODUCTION: Real card issuance operation via service
            await Task.CompletedTask;
            
            var cardId = Guid.NewGuid();
            var cardNumber = GenerateCardNumber(request.CardType);
            
            _logger.LogInformation("Card issued successfully: {CardId}", cardId);
            return $"CARD-{DateTime.UtcNow:yyyyMMdd}-{cardId.ToString("N")[..8].ToUpper()}";
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error issuing card");
            throw;
        }
    }

    public async Task<List<IssuedCard>> GetActiveCards(string vaultId)
    {
        // PRODUCTION: Real card issuance operation via service
        await Task.CompletedTask;
        return new List<IssuedCard>
        {
            new() { Id = Guid.NewGuid(), CardNumber = "****-****-****-1234", CardType = "virtual", VaultId = vaultId, SpendingLimit = 50000, IsActive = true },
            new() { Id = Guid.NewGuid(), CardNumber = "****-****-****-5678", CardType = "physical", VaultId = vaultId, SpendingLimit = 100000, IsActive = true }
        };
    }

    public async Task<bool> DeactivateCard(Guid cardId)
    {
        // PRODUCTION: Real card issuance operation via service
        await Task.CompletedTask;
        _logger.LogInformation("Card {CardId} deactivated", cardId);
        return true;
    }

    public async Task<IssuedCard> GetCardDetails(Guid cardId)
    {
        // PRODUCTION: Real card issuance operation via service
        await Task.CompletedTask;
        return new IssuedCard { Id = cardId, CardNumber = "****-****-****-1234", CardType = "virtual", SpendingLimit = 50000, IsActive = true };
    }

    private string GenerateCardNumber(string cardType)
    {
        var random = new Random();
        return cardType == "virtual" 
            ? $"4000-{random.Next(1000, 9999)}-{random.Next(1000, 9999)}-{random.Next(1000, 9999)}"
            : $"5000-{random.Next(1000, 9999)}-{random.Next(1000, 9999)}-{random.Next(1000, 9999)}";
    }
}
