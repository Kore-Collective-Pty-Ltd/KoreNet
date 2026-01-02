using Microsoft.Extensions.Logging;

namespace KoreCardOrchestrator.Module.Services;

/// <summary>
/// PRODUCTION Card Orchestration Service
/// All methods require real Fabric.Data gRPC integration - no in-memory storage allowed
/// </summary>
public class CardOrchestrationService : ICardOrchestrationService
{
    private readonly ILogger<CardOrchestrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    // PRODUCTION: In-memory storage removed - all data must be persisted via Fabric.Data gRPC
    // ConcurrentDictionary storage patterns are NOT allowed in production

    public CardOrchestrationService(ILogger<CardOrchestrationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<CardIssuanceResult> IssueCardAsync(CardIssuanceRequest request)
    {
        _logger.LogError("PRODUCTION: IssueCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card issuance requires real card processor integration (Marqeta, Galileo, etc.). " +
            "No local card generation allowed in production.");
    }

    public Task<CardActivationResult> ActivateCardAsync(string cardId, CardActivationRequest request)
    {
        _logger.LogError("PRODUCTION: ActivateCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card activation requires real card processor integration. " +
            "No in-memory card state allowed in production.");
    }

    public Task<bool> DeactivateCardAsync(string cardId, string reason)
    {
        _logger.LogError("PRODUCTION: DeactivateCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card deactivation requires real card processor integration. " +
            "No in-memory card state allowed in production.");
    }

    public Task<CardDetails> GetCardDetailsAsync(string cardId)
    {
        _logger.LogError("PRODUCTION: GetCardDetailsAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Card details retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory card storage allowed in production.");
    }

    public Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId)
    {
        _logger.LogError("PRODUCTION: GetUserCardsAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "User cards retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory card storage allowed in production.");
    }

    public Task<CardTransactionResult> ProcessTransactionAsync(CardTransactionRequest request)
    {
        _logger.LogError("PRODUCTION: ProcessTransactionAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Transaction processing requires real card processor integration (Marqeta, Galileo, etc.). " +
            "No local transaction simulation allowed in production.");
    }

    public Task<bool> SetCardLimitsAsync(string cardId, CardLimits limits)
    {
        _logger.LogError("PRODUCTION: SetCardLimitsAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card limits update requires real card processor integration. " +
            "No in-memory card state allowed in production.");
    }

    public Task<CardLimits> GetCardLimitsAsync(string cardId)
    {
        _logger.LogError("PRODUCTION: GetCardLimitsAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Card limits retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory card storage allowed in production.");
    }

    public Task<bool> BlockCardAsync(string cardId, string reason)
    {
        _logger.LogError("PRODUCTION: BlockCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card blocking requires real card processor integration. " +
            "No in-memory card state allowed in production.");
    }

    public Task<bool> UnblockCardAsync(string cardId)
    {
        _logger.LogError("PRODUCTION: UnblockCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card unblocking requires real card processor integration. " +
            "No in-memory card state allowed in production.");
    }

    public Task<CardReplacementResult> RequestReplacementAsync(string cardId, CardReplacementRequest request)
    {
        _logger.LogError("PRODUCTION: RequestReplacementAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card replacement requires real card processor integration. " +
            "No local card generation allowed in production.");
    }

    public Task<PinChangeResult> ChangePinAsync(string cardId, PinChangeRequest request)
    {
        _logger.LogError("PRODUCTION: ChangePinAsync requires real card processor integration");
        throw new InvalidOperationException(
            "PIN change requires real card processor integration. " +
            "No simulated PIN operations allowed in production.");
    }

    public Task<IEnumerable<CardTransaction>> GetTransactionHistoryAsync(string cardId, DateTime from, DateTime to)
    {
        _logger.LogError("PRODUCTION: GetTransactionHistoryAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Transaction history retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory transaction storage allowed in production.");
    }

    public Task<CardBalanceInfo> GetCardBalanceAsync(string cardId)
    {
        _logger.LogError("PRODUCTION: GetCardBalanceAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card balance retrieval requires real card processor integration. " +
            "No hardcoded balances allowed in production.");
    }

    public Task<bool> TopUpCardAsync(string cardId, TopUpRequest request)
    {
        _logger.LogError("PRODUCTION: TopUpCardAsync requires real card processor integration");
        throw new InvalidOperationException(
            "Card top-up requires real card processor integration. " +
            "No simulated top-up operations allowed in production.");
    }
}
