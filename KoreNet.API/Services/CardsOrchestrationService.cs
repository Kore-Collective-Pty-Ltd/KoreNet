using Microsoft.Extensions.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ICardsOrchestrationService
    {
        Task<CardOperationResult> OrchestrateCardActivationAsync(string cardId, string vaultId);
        Task<CardOperationResult> OrchestrateCardFundingAsync(string cardId, string vaultId, decimal amount);
        Task<CardOperationResult> OrchestrateCardTransactionAsync(string cardId, decimal amount, string merchantName);
        Task BroadcastCardEventAsync(string eventType, object eventData);
    }

    public class CardsOrchestrationService : ICardsOrchestrationService
    {
        private readonly ILogger<CardsOrchestrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IVaultHandler _vaultHandler;
        private readonly IVaultToCardFundingService _vaultToCardFundingService;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly ICrossModuleValidationService _validationService;

        public CardsOrchestrationService(
            ILogger<CardsOrchestrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IVaultHandler vaultHandler,
            IVaultToCardFundingService vaultToCardFundingService,
            INotificationOrchestrationService notificationService,
            ICrossModuleValidationService validationService)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _vaultHandler = vaultHandler;
            _vaultToCardFundingService = vaultToCardFundingService;
            _notificationService = notificationService;
            _validationService = validationService;
        }

        public async Task<CardOperationResult> OrchestrateCardActivationAsync(string cardId, string vaultId)
        {
            try
            {
                _logger.LogInformation("Orchestrating card activation: {CardId} with vault {VaultId}", cardId, vaultId);

                await _validationService.ValidateCardVaultLinkageAsync(cardId, vaultId);

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:CARD_ACTIVATION", new { cardId, checkType = "CARD_ACTIVATION", timestamp = DateTime.UtcNow }));

                await BroadcastCardEventAsync("CARD_ACTIVATED", new { cardId, vaultId, timestamp = DateTime.UtcNow });

                await _notificationService.NotifyCardActivationAsync(cardId, vaultId);

                await _auditTrail.LogAsync("CardActivationOrchestrated", new { cardId, vaultId });

                return new CardOperationResult { Success = true, CardId = cardId, Message = "Card activated successfully" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card activation orchestration failed for {CardId}", cardId);
                throw;
            }
        }

        public async Task<CardOperationResult> OrchestrateCardFundingAsync(string cardId, string vaultId, decimal amount)
        {
            try
            {
                _logger.LogInformation("Orchestrating card funding: {CardId} from vault {VaultId}, amount {Amount}", cardId, vaultId, amount);

                await _validationService.ValidateCardFundingAsync(cardId, vaultId, amount);

                var fundingResult = await _vaultToCardFundingService.ProcessVaultToCardTransactionAsync(new VaultToCardTransactionRequest
                {
                    VaultKoreId = vaultId,
                    CardId = cardId,
                    Amount = amount,
                    TransactionType = "funding"
                });

                await BroadcastCardEventAsync("CARD_FUNDED", new { cardId, vaultId, amount, transactionId = fundingResult.TransactionId });

                await _notificationService.NotifyCardFundingAsync(cardId, amount);

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:CARD_FUNDING", new { transactionId = fundingResult.TransactionId, checkType = "CARD_FUNDING", timestamp = DateTime.UtcNow }));

                return new CardOperationResult { Success = true, CardId = cardId, TransactionId = fundingResult.TransactionId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card funding orchestration failed for {CardId}", cardId);
                throw;
            }
        }

        public async Task<CardOperationResult> OrchestrateCardTransactionAsync(string cardId, decimal amount, string merchantName)
        {
            try
            {
                await _validationService.ValidateCardTransactionAsync(cardId, amount);

                await BroadcastCardEventAsync("CARD_TRANSACTION", new { cardId, amount, merchantName });

                _ = Task.Run(async () => await _auditTrail.LogAsync("ComplianceCheck:CARD_TRANSACTION", new { cardId, checkType = "CARD_TRANSACTION", timestamp = DateTime.UtcNow }));

                return new CardOperationResult { Success = true, CardId = cardId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Card transaction orchestration failed for {CardId}", cardId);
                throw;
            }
        }

        public async Task BroadcastCardEventAsync(string eventType, object eventData)
        {
            await _messageBus.PublishAsync("korenet.cards", new { EventType = eventType, Data = eventData, Timestamp = DateTime.UtcNow });
            
            await _auditTrail.LogAsync("CardEventBroadcasted", new { eventType, eventData });
        }
    }

    public class CardOperationResult
    {
        public bool Success { get; set; }
        public string CardId { get; set; }
        public string TransactionId { get; set; }
        public string Message { get; set; }
    }
}
