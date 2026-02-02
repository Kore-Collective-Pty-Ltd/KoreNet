using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CardIssuance;
using Common.Fabric.CardIssuance.Cosmos;
using Common.Fabric.CardIssuance.Sentinel;
using System.Security.Cryptography;

namespace Fabric.Data.Services.CardIssuance
{
    /// <summary>
    /// Production service for KoreOne Global Black Mastercard World Elite card issuance.
    /// Implements complete card lifecycle management with LICK authorization.
    /// </summary>
    public interface IKoreOneCardIssuanceService
    {
        Task<CardStockBatchResult> RegisterCardStockBatchAsync(RegisterCardStockBatchRequest request);
        Task<CardStockBatchResult> UpdateCardStockBatchStatusAsync(UpdateCardStockBatchStatusRequest request);
        Task<ReserveCardStockResult> ReserveCardStockItemAsync(ReserveCardStockItemRequest request);
        Task<IssueCardResult> IssueCardAsync(IssueCardRequest request);
        Task<ActivateCardResult> ActivateCardAsync(ActivateCardRequest request);
        Task<SuspendCardResult> SuspendCardAsync(SuspendCardRequest request);
        Task<UnsuspendCardResult> UnsuspendCardAsync(UnsuspendCardRequest request);
        Task<CloseCardResult> CloseCardAsync(CloseCardRequest request);
        Task<ReplaceCardResult> ReplaceCardAsync(ReplaceCardRequest request);
        Task<CardStatusResult> GetCardStatusAsync(string externalCardId);
        Task<CardDetailsResult> GetCardDetailsAsync(string externalCardId);
    }

    public class KoreOneCardIssuanceService : IKoreOneCardIssuanceService
    {
        private readonly FabricDbContext _dbContext;
        private readonly ICardIssuanceSentinelService _sentinelService;
        private readonly ICardIssuanceEventStore _eventStore;
        private readonly ICardProcessorIntegration _processorIntegration;
        private readonly ILickSigningService _lickSigning;
        private readonly IAuditTrailService _auditTrail;
        private readonly ILogger<KoreOneCardIssuanceService> _logger;

        private const string PROGRAM_CODE = "KOREONE_GLOBAL_BLACK_WE";
        private const string SCHEME = "MASTERCARD";
        private const string PRODUCT_TIER = "WORLD_ELITE";
        private const int DAMPENING_WINDOW_HOURS = 72;

        public KoreOneCardIssuanceService(
            FabricDbContext dbContext,
            ICardIssuanceSentinelService sentinelService,
            ICardIssuanceEventStore eventStore,
            ICardProcessorIntegration processorIntegration,
            ILickSigningService lickSigning,
            IAuditTrailService auditTrail,
            ILogger<KoreOneCardIssuanceService> logger)
        {
            _dbContext = dbContext;
            _sentinelService = sentinelService;
            _eventStore = eventStore;
            _processorIntegration = processorIntegration;
            _lickSigning = lickSigning;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<CardStockBatchResult> RegisterCardStockBatchAsync(RegisterCardStockBatchRequest request)
        {
            _logger.LogInformation("Registering card stock batch: {BatchRef} from {Supplier}", request.BatchRef, request.Supplier);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new CardStockBatchResult { Success = false, Error = "LICK signature validation failed" };
            }

            var existingBatch = await _dbContext.CardStockBatches
                .FirstOrDefaultAsync(b => b.BatchRef == request.BatchRef);

            if (existingBatch != null)
            {
                return new CardStockBatchResult { Success = false, Error = $"Batch with reference {request.BatchRef} already exists" };
            }

            var batch = new CardStockBatchEntity
            {
                Scheme = SCHEME,
                ProductTier = PRODUCT_TIER,
                ProgramCode = PROGRAM_CODE,
                Supplier = request.Supplier,
                BatchRef = request.BatchRef,
                Quantity = request.Quantity,
                Status = CardStockBatchStatus.RECEIVED,
                BinRange = request.BinRange,
                CardDesignRef = request.CardDesignRef,
                ChipType = request.ChipType,
                ContactlessEnabled = request.ContactlessEnabled,
                DualInterface = request.DualInterface,
                SupplierInvoiceRef = request.SupplierInvoiceRef,
                SupplierDeliveryNote = request.SupplierDeliveryNote,
                WarehouseLocation = request.WarehouseLocation,
                Notes = request.Notes,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                ReceivedAt = DateTime.UtcNow,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _dbContext.CardStockBatches.Add(batch);
            await _dbContext.SaveChangesAsync();

            for (int i = 0; i < request.Quantity; i++)
            {
                var item = new CardStockItemEntity
                {
                    BatchId = batch.Id,
                    Status = CardStockItemStatus.BLANK,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };
                _dbContext.CardStockItems.Add(item);
            }
            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardStockBatchReceivedEvent
            {
                AggregateId = batch.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BatchId = batch.Id,
                Supplier = batch.Supplier,
                BatchRef = batch.BatchRef,
                Quantity = batch.Quantity,
                BinRange = batch.BinRange,
                Scheme = SCHEME,
                ProductTier = PRODUCT_TIER,
                LickSignatureHash = batch.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.BATCH_RECEIVED,
                SubjectType = CardIssuanceAuditSubjectType.CARD_STOCK_BATCH,
                SubjectId = batch.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new { batch.BatchRef, batch.Supplier, batch.Quantity }),
                LickSignatureHash = batch.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            _logger.LogInformation("Card stock batch {BatchId} registered with {Quantity} items", batch.Id, batch.Quantity);

            return new CardStockBatchResult
            {
                Success = true,
                BatchId = batch.Id,
                BatchRef = batch.BatchRef,
                Status = batch.Status
            };
        }

        public async Task<CardStockBatchResult> UpdateCardStockBatchStatusAsync(UpdateCardStockBatchStatusRequest request)
        {
            _logger.LogInformation("Updating card stock batch {BatchId} status to {NewStatus}", request.BatchId, request.NewStatus);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new CardStockBatchResult { Success = false, Error = "LICK signature validation failed" };
            }

            var batch = await _dbContext.CardStockBatches.FindAsync(request.BatchId);
            if (batch == null)
            {
                return new CardStockBatchResult { Success = false, Error = $"Batch {request.BatchId} not found" };
            }

            var previousStatus = batch.Status;

            if (!IsValidStatusTransition(previousStatus, request.NewStatus))
            {
                return new CardStockBatchResult
                {
                    Success = false,
                    Error = $"Invalid status transition from {previousStatus} to {request.NewStatus}"
                };
            }

            batch.Status = request.NewStatus;
            batch.UpdatedAt = DateTime.UtcNow;

            switch (request.NewStatus)
            {
                case CardStockBatchStatus.QC_PASSED:
                    batch.QcPassedAt = DateTime.UtcNow;
                    break;
                case CardStockBatchStatus.LOCKED:
                    batch.LockedAt = DateTime.UtcNow;
                    break;
                case CardStockBatchStatus.DEPLETED:
                    batch.DepletedAt = DateTime.UtcNow;
                    break;
            }

            await _dbContext.SaveChangesAsync();

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = GetBatchStatusEventType(request.NewStatus),
                SubjectType = CardIssuanceAuditSubjectType.CARD_STOCK_BATCH,
                SubjectId = batch.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { Status = previousStatus }),
                NewStateJson = JsonSerializer.Serialize(new { Status = request.NewStatus }),
                PayloadJson = JsonSerializer.Serialize(new { request.Notes }),
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                ProgramCode = PROGRAM_CODE
            });

            return new CardStockBatchResult
            {
                Success = true,
                BatchId = batch.Id,
                BatchRef = batch.BatchRef,
                Status = batch.Status,
                PreviousStatus = previousStatus
            };
        }

        public async Task<ReserveCardStockResult> ReserveCardStockItemAsync(ReserveCardStockItemRequest request)
        {
            _logger.LogInformation("Reserving card stock item from batch {BatchId} for tenant {TenantId}", request.BatchId, request.TenantId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ReserveCardStockResult { Success = false, Error = "LICK signature validation failed" };
            }

            var batch = await _dbContext.CardStockBatches.FindAsync(request.BatchId);
            if (batch == null)
            {
                return new ReserveCardStockResult { Success = false, Error = $"Batch {request.BatchId} not found" };
            }

            if (batch.Status != CardStockBatchStatus.QC_PASSED && batch.Status != CardStockBatchStatus.LOCKED)
            {
                return new ReserveCardStockResult { Success = false, Error = $"Batch status {batch.Status} does not allow reservations" };
            }

            var availableItem = await _dbContext.CardStockItems
                .Where(i => i.BatchId == request.BatchId && i.Status == CardStockItemStatus.BLANK)
                .FirstOrDefaultAsync();

            if (availableItem == null)
            {
                return new ReserveCardStockResult { Success = false, Error = "No available card stock items in batch" };
            }

            availableItem.Status = CardStockItemStatus.RESERVED;
            availableItem.ReservedForTenantId = request.TenantId;
            availableItem.ReservedAt = DateTime.UtcNow;
            availableItem.UpdatedAt = DateTime.UtcNow;
            availableItem.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardStockItemReservedEvent
            {
                AggregateId = availableItem.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                ItemId = availableItem.Id,
                BatchId = availableItem.BatchId,
                ReservedForTenantId = request.TenantId,
                PhysicalSerialRef = availableItem.PhysicalSerialRef,
                LickSignatureHash = availableItem.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.STOCK_ITEM_RESERVED,
                SubjectType = CardIssuanceAuditSubjectType.CARD_STOCK_ITEM,
                SubjectId = availableItem.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new { request.TenantId, availableItem.BatchId }),
                LickSignatureHash = availableItem.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new ReserveCardStockResult
            {
                Success = true,
                ItemId = availableItem.Id,
                PhysicalSerialRef = availableItem.PhysicalSerialRef,
                ChipUid = availableItem.ChipUid
            };
        }

        public async Task<IssueCardResult> IssueCardAsync(IssueCardRequest request)
        {
            _logger.LogInformation("Issuing card for KoreID {KoreId}, Type={CardType}, Scheme={Scheme}, Tier={ProductTier}", 
                request.CardholderKoreId, request.CardType, request.Scheme, request.ProductTier);

            // Validate scheme
            var validSchemes = new[] { "MASTERCARD", "VISA" };
            if (!validSchemes.Contains(request.Scheme.ToUpperInvariant()))
            {
                return new IssueCardResult { Success = false, Error = $"Invalid scheme '{request.Scheme}'. Must be MASTERCARD or VISA." };
            }

            // Validate product tier
            var validTiers = new[] { "WORLD_ELITE", "INFINITE", "BLACK", "PLATINUM", "SIGNATURE" };
            if (!validTiers.Contains(request.ProductTier.ToUpperInvariant()))
            {
                return new IssueCardResult { Success = false, Error = $"Invalid product tier '{request.ProductTier}'. Must be one of: {string.Join(", ", validTiers)}" };
            }

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning(), request.LickVariant))
            {
                return new IssueCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var sentinelEvaluation = await _sentinelService.EvaluateCardOperationAsync(new CardOperationContext
            {
                OperationType = CardOperationType.CARD_ISSUANCE,
                HasValidLickSignature = true
            });

            if (sentinelEvaluation.RecommendedAction == SentinelAction.BLOCK_PERMANENT)
            {
                return new IssueCardResult { Success = false, Error = "Card issuance blocked by Sentinel" };
            }

            CardStockItemEntity? stockItem = null;
            if (request.CardType == "PHYSICAL" && request.CardStockItemId.HasValue)
            {
                stockItem = await _dbContext.CardStockItems.FindAsync(request.CardStockItemId.Value);
                if (stockItem == null || stockItem.Status != CardStockItemStatus.RESERVED)
                {
                    return new IssueCardResult { Success = false, Error = "Invalid or unreserved card stock item" };
                }
            }

            var processorResult = await _processorIntegration.RequestCardIssuanceAsync(new ProcessorIssuanceRequest
            {
                ProgramCode = PROGRAM_CODE,
                CardType = request.CardType,
                CardholderNameEncrypted = request.CardholderNameEncrypted,
                BillingAddressEncrypted = request.BillingAddressEncrypted
            });

            if (!processorResult.Success)
            {
                return new IssueCardResult { Success = false, Error = $"Processor issuance failed: {processorResult.Error}" };
            }

            // Determine program code based on scheme and tier
            var programCode = $"KOREONE_{request.Scheme.ToUpperInvariant()}_{request.ProductTier.ToUpperInvariant()}";

            var externalCardId = new Guid(RandomNumberGenerator.GetBytes(16));
            var issuedCard = new IssuedCardEntity
            {
                ExternalCardId = externalCardId,
                ProgramCode = programCode,
                ProcessorCardRef = processorResult.ProcessorCardRef,
                MaskedPan = processorResult.MaskedPan,
                ExpiryMmyy = processorResult.ExpiryMmyy,
                Scheme = request.Scheme.ToUpperInvariant(),
                ProductTier = request.ProductTier.ToUpperInvariant(),
                CardType = request.CardType,
                LifecycleStatus = IssuedCardLifecycleStatus.ISSUED,
                ActivationStatus = IssuedCardActivationStatus.NOT_ACTIVATED,
                CvvStatus = "PROCESSOR_SIDE_ONLY",
                PinStatus = IssuedCardPinStatus.UNKNOWN,
                CardholderKoreId = request.CardholderKoreId,
                CardholderNameEncrypted = request.CardholderNameEncrypted,
                BillingAddressEncrypted = request.BillingAddressEncrypted,
                ShippingAddressEncrypted = request.ShippingAddressEncrypted,
                CardStockItemId = stockItem?.Id,
                LimitsProfileId = request.LimitsProfileId,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _dbContext.IssuedCards.Add(issuedCard);

            if (stockItem != null)
            {
                stockItem.Status = CardStockItemStatus.PERSONALIZED;
                stockItem.PersonalizedAt = DateTime.UtcNow;
                stockItem.IssuedCardId = issuedCard.Id;
                stockItem.UpdatedAt = DateTime.UtcNow;
            }

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardIssuedEvent
            {
                AggregateId = issuedCard.Id.ToString(),
                PartitionKey = programCode,
                IssuedCardId = issuedCard.Id,
                ExternalCardId = externalCardId,
                MaskedPan = issuedCard.MaskedPan,
                ExpiryMmyy = issuedCard.ExpiryMmyy,
                ProcessorCardRef = issuedCard.ProcessorCardRef,
                Scheme = request.Scheme.ToUpperInvariant(),
                ProductTier = request.ProductTier.ToUpperInvariant(),
                LickSignatureHash = issuedCard.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.CARD_ISSUED,
                SubjectType = CardIssuanceAuditSubjectType.ISSUED_CARD,
                SubjectId = issuedCard.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new
                {
                    issuedCard.ExternalCardId,
                    issuedCard.MaskedPan,
                    issuedCard.CardType,
                    issuedCard.CardholderKoreId,
                    issuedCard.Scheme,
                    issuedCard.ProductTier
                }),
                LickSignatureHash = issuedCard.LickSignatureHash,
                ProgramCode = programCode
            });

            _logger.LogInformation("Card {ExternalCardId} issued successfully with masked PAN {MaskedPan}", externalCardId, issuedCard.MaskedPan);

            return new IssueCardResult
            {
                Success = true,
                IssuedCardId = issuedCard.Id,
                ExternalCardId = externalCardId.ToString(),
                MaskedPan = issuedCard.MaskedPan,
                ExpiryMmyy = issuedCard.ExpiryMmyy,
                LifecycleStatus = issuedCard.LifecycleStatus,
                ActivationStatus = issuedCard.ActivationStatus
            };
        }

        public async Task<ActivateCardResult> ActivateCardAsync(ActivateCardRequest request)
        {
            _logger.LogInformation("Activating card {ExternalCardId}", request.ExternalCardId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning(), request.LickVariant))
            {
                return new ActivateCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (card == null)
            {
                return new ActivateCardResult { Success = false, Error = "Card not found" };
            }

            if (card.LifecycleStatus != IssuedCardLifecycleStatus.ISSUED)
            {
                return new ActivateCardResult { Success = false, Error = $"Card cannot be activated from status {card.LifecycleStatus}" };
            }

            if (card.ActivationStatus == IssuedCardActivationStatus.ACTIVATED)
            {
                return new ActivateCardResult { Success = false, Error = "Card is already activated" };
            }

            var processorResult = await _processorIntegration.ActivateCardAsync(card.ProcessorCardRef!, request.ActivationCode);
            if (!processorResult.Success)
            {
                return new ActivateCardResult { Success = false, Error = $"Processor activation failed: {processorResult.Error}" };
            }

            var activatedAt = DateTime.UtcNow;
            var dampeningEndsAt = activatedAt.AddHours(DAMPENING_WINDOW_HOURS);

            card.LifecycleStatus = IssuedCardLifecycleStatus.ACTIVE;
            card.ActivationStatus = IssuedCardActivationStatus.ACTIVATED;
            card.ActivatedAt = activatedAt;
            card.UpdatedAt = DateTime.UtcNow;
            card.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardActivatedEvent
            {
                AggregateId = card.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                IssuedCardId = card.Id,
                ExternalCardId = card.ExternalCardId,
                ActivatedAt = activatedAt,
                DampeningWindowEndsAt = dampeningEndsAt,
                LickSignatureHash = card.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.CARD_ACTIVATED,
                SubjectType = CardIssuanceAuditSubjectType.ISSUED_CARD,
                SubjectId = card.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { LifecycleStatus = IssuedCardLifecycleStatus.ISSUED, ActivationStatus = IssuedCardActivationStatus.NOT_ACTIVATED }),
                NewStateJson = JsonSerializer.Serialize(new { card.LifecycleStatus, card.ActivationStatus }),
                PayloadJson = JsonSerializer.Serialize(new { ActivatedAt = activatedAt, DampeningEndsAt = dampeningEndsAt }),
                LickSignatureHash = card.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            _logger.LogInformation("Card {ExternalCardId} activated. Dampening window ends at {DampeningEndsAt}", request.ExternalCardId, dampeningEndsAt);

            return new ActivateCardResult
            {
                Success = true,
                LifecycleStatus = card.LifecycleStatus,
                ActivationStatus = card.ActivationStatus,
                ActivatedAt = activatedAt,
                DampeningWindowEndsAt = dampeningEndsAt
            };
        }

        public async Task<SuspendCardResult> SuspendCardAsync(SuspendCardRequest request)
        {
            _logger.LogInformation("Suspending card {ExternalCardId}: {Reason}", request.ExternalCardId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new SuspendCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (card == null)
            {
                return new SuspendCardResult { Success = false, Error = "Card not found" };
            }

            if (card.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED)
            {
                return new SuspendCardResult { Success = false, Error = "Cannot suspend a closed card" };
            }

            if (card.LifecycleStatus == IssuedCardLifecycleStatus.SUSPENDED)
            {
                return new SuspendCardResult { Success = false, Error = "Card is already suspended" };
            }

            var processorResult = await _processorIntegration.SuspendCardAsync(card.ProcessorCardRef!, request.Reason);
            if (!processorResult.Success)
            {
                return new SuspendCardResult { Success = false, Error = $"Processor suspension failed: {processorResult.Error}" };
            }

            var previousStatus = card.LifecycleStatus;
            var suspendedAt = DateTime.UtcNow;

            card.LifecycleStatus = IssuedCardLifecycleStatus.SUSPENDED;
            card.SuspendedAt = suspendedAt;
            card.UpdatedAt = DateTime.UtcNow;
            card.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            var bindings = await _dbContext.VaultInstrumentBindings
                .Where(b => b.IssuedCardId == card.Id && b.BindingState != VaultBindingState.UNBOUND)
                .ToListAsync();

            foreach (var binding in bindings)
            {
                binding.SpendingState = VaultSpendingState.HARD_BLOCK;
                binding.UpdatedAt = DateTime.UtcNow;
            }

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardSuspendedEvent
            {
                AggregateId = card.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                IssuedCardId = card.Id,
                ExternalCardId = card.ExternalCardId,
                Reason = request.Reason,
                SuspendedAt = suspendedAt,
                LickSignatureHash = card.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.CARD_SUSPENDED,
                SubjectType = CardIssuanceAuditSubjectType.ISSUED_CARD,
                SubjectId = card.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { LifecycleStatus = previousStatus }),
                NewStateJson = JsonSerializer.Serialize(new { card.LifecycleStatus }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.InitiatedBy, BindingsFrozen = bindings.Count }),
                LickSignatureHash = card.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new SuspendCardResult
            {
                Success = true,
                LifecycleStatus = card.LifecycleStatus,
                SuspendedAt = suspendedAt
            };
        }

        public async Task<UnsuspendCardResult> UnsuspendCardAsync(UnsuspendCardRequest request)
        {
            _logger.LogInformation("Unsuspending card {ExternalCardId}", request.ExternalCardId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new UnsuspendCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (card == null)
            {
                return new UnsuspendCardResult { Success = false, Error = "Card not found" };
            }

            if (card.LifecycleStatus != IssuedCardLifecycleStatus.SUSPENDED)
            {
                return new UnsuspendCardResult { Success = false, Error = "Card is not suspended" };
            }

            var processorResult = await _processorIntegration.UnsuspendCardAsync(card.ProcessorCardRef!);
            if (!processorResult.Success)
            {
                return new UnsuspendCardResult { Success = false, Error = $"Processor unsuspension failed: {processorResult.Error}" };
            }

            card.LifecycleStatus = IssuedCardLifecycleStatus.ACTIVE;
            card.SuspendedAt = null;
            card.UpdatedAt = DateTime.UtcNow;
            card.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardUnsuspendedEvent
            {
                AggregateId = card.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                IssuedCardId = card.Id,
                ExternalCardId = card.ExternalCardId,
                Reason = request.Reason,
                ApprovedBy = request.ApprovedBy,
                LickSignatureHash = card.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.CARD_UNSUSPENDED,
                SubjectType = CardIssuanceAuditSubjectType.ISSUED_CARD,
                SubjectId = card.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { LifecycleStatus = IssuedCardLifecycleStatus.SUSPENDED }),
                NewStateJson = JsonSerializer.Serialize(new { card.LifecycleStatus }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.ApprovedBy }),
                LickSignatureHash = card.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new UnsuspendCardResult
            {
                Success = true,
                LifecycleStatus = card.LifecycleStatus
            };
        }

        public async Task<CloseCardResult> CloseCardAsync(CloseCardRequest request)
        {
            _logger.LogInformation("Closing card {ExternalCardId}: {Reason}", request.ExternalCardId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new CloseCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (card == null)
            {
                return new CloseCardResult { Success = false, Error = "Card not found" };
            }

            if (card.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED)
            {
                return new CloseCardResult { Success = false, Error = "Card is already closed" };
            }

            var processorResult = await _processorIntegration.CloseCardAsync(card.ProcessorCardRef!, request.Reason);
            if (!processorResult.Success)
            {
                return new CloseCardResult { Success = false, Error = $"Processor closure failed: {processorResult.Error}" };
            }

            var previousStatus = card.LifecycleStatus;
            var closedAt = DateTime.UtcNow;

            card.LifecycleStatus = IssuedCardLifecycleStatus.CLOSED;
            card.ClosedAt = closedAt;
            card.ClosureReason = request.Reason;
            card.ClosureRequestedBy = request.RequestedBy;
            card.UpdatedAt = DateTime.UtcNow;
            card.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            var bindings = await _dbContext.VaultInstrumentBindings
                .Where(b => b.IssuedCardId == card.Id && b.BindingState != VaultBindingState.UNBOUND)
                .ToListAsync();

            foreach (var binding in bindings)
            {
                binding.BindingState = VaultBindingState.UNBOUND;
                binding.SpendingState = VaultSpendingState.HARD_BLOCK;
                binding.UnboundAt = closedAt;
                binding.UnbindReason = "Card closed";
                binding.UpdatedAt = DateTime.UtcNow;
            }

            if (card.CardStockItemId.HasValue)
            {
                var stockItem = await _dbContext.CardStockItems.FindAsync(card.CardStockItemId.Value);
                if (stockItem != null)
                {
                    stockItem.Status = CardStockItemStatus.DESTROYED;
                    stockItem.DestroyedAt = closedAt;
                    stockItem.DestructionReason = "Card closed";
                    stockItem.UpdatedAt = DateTime.UtcNow;
                }
            }

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new CardClosedEvent
            {
                AggregateId = card.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                IssuedCardId = card.Id,
                ExternalCardId = card.ExternalCardId,
                ClosureReason = request.Reason,
                ClosureRequestedBy = request.RequestedBy,
                ClosedAt = closedAt,
                LickSignatureHash = card.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.CARD_CLOSED,
                SubjectType = CardIssuanceAuditSubjectType.ISSUED_CARD,
                SubjectId = card.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { LifecycleStatus = previousStatus }),
                NewStateJson = JsonSerializer.Serialize(new { card.LifecycleStatus }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.RequestedBy, BindingsUnbound = bindings.Count }),
                LickSignatureHash = card.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new CloseCardResult
            {
                Success = true,
                LifecycleStatus = card.LifecycleStatus,
                ClosedAt = closedAt
            };
        }

        public async Task<ReplaceCardResult> ReplaceCardAsync(ReplaceCardRequest request)
        {
            _logger.LogInformation("Replacing card {ExternalCardId}: {Reason}", request.ExternalCardId, request.ReplacementReason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ReplaceCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var oldCard = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (oldCard == null)
            {
                return new ReplaceCardResult { Success = false, Error = "Card not found" };
            }

            var closeResult = await CloseCardAsync(new CloseCardRequest
            {
                ExternalCardId = request.ExternalCardId,
                Reason = $"Replaced: {request.ReplacementReason}",
                RequestedBy = "SYSTEM_REPLACEMENT",
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp
            });

            if (!closeResult.Success)
            {
                return new ReplaceCardResult { Success = false, Error = $"Failed to close old card: {closeResult.Error}" };
            }

            var issueResult = await IssueCardAsync(new IssueCardRequest
            {
                CardholderKoreId = oldCard.CardholderKoreId,
                CardType = oldCard.CardType,
                Scheme = oldCard.Scheme,
                ProductTier = oldCard.ProductTier,
                CardStockItemId = request.NewCardStockItemId,
                LimitsProfileId = request.TransferLimits ? oldCard.LimitsProfileId : null,
                CardholderNameEncrypted = oldCard.CardholderNameEncrypted,
                BillingAddressEncrypted = oldCard.BillingAddressEncrypted,
                ShippingAddressEncrypted = request.ShippingAddressEncrypted ?? oldCard.ShippingAddressEncrypted,
                LickSignature = request.LickSignature,
                LickTimestamp = request.LickTimestamp,
                LickVariant = "replacement"
            });

            if (!issueResult.Success)
            {
                return new ReplaceCardResult { Success = false, Error = $"Failed to issue replacement card: {issueResult.Error}" };
            }

            var newCard = await _dbContext.IssuedCards.FindAsync(issueResult.IssuedCardId);
            if (newCard != null)
            {
                newCard.ReplacementForCardId = oldCard.Id;
                newCard.ReplacementReason = request.ReplacementReason;
                await _dbContext.SaveChangesAsync();
            }

            if (request.TransferVaultBinding)
            {
                var oldBindings = await _dbContext.VaultInstrumentBindings
                    .Where(b => b.IssuedCardId == oldCard.Id)
                    .ToListAsync();

                foreach (var oldBinding in oldBindings)
                {
                    var newBinding = new VaultInstrumentBindingEntity
                    {
                        VaultId = oldBinding.VaultId,
                        InstrumentType = "CARD",
                        IssuedCardId = issueResult.IssuedCardId,
                        BindingState = VaultBindingState.PENDING_ACTIVATION,
                        SpendingState = VaultSpendingState.HARD_BLOCK,
                        LimitsProfileId = oldBinding.LimitsProfileId,
                        LiquidityDirection = oldBinding.LiquidityDirection,
                        KoreId = oldBinding.KoreId,
                        AutoTopupEnabled = oldBinding.AutoTopupEnabled,
                        AutoTopupThreshold = oldBinding.AutoTopupThreshold,
                        AutoTopupAmount = oldBinding.AutoTopupAmount,
                        AutoTopupCurrency = oldBinding.AutoTopupCurrency,
                        LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                        CreatedAt = DateTime.UtcNow,
                        UpdatedAt = DateTime.UtcNow
                    };
                    _dbContext.VaultInstrumentBindings.Add(newBinding);
                }
                await _dbContext.SaveChangesAsync();
            }

            await _eventStore.AppendEventAsync(new CardReplacedEvent
            {
                AggregateId = newCard?.Id.ToString() ?? issueResult.IssuedCardId.ToString(),
                PartitionKey = PROGRAM_CODE,
                OldIssuedCardId = oldCard.Id,
                NewIssuedCardId = issueResult.IssuedCardId,
                NewExternalCardId = Guid.Parse(issueResult.ExternalCardId),
                ReplacementReason = request.ReplacementReason,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature)
            });

            return new ReplaceCardResult
            {
                Success = true,
                NewIssuedCardId = issueResult.IssuedCardId,
                NewExternalCardId = issueResult.ExternalCardId,
                NewMaskedPan = issueResult.MaskedPan,
                NewExpiryMmyy = issueResult.ExpiryMmyy
            };
        }

        public async Task<CardStatusResult> GetCardStatusAsync(string externalCardId)
        {
            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(externalCardId));

            if (card == null)
            {
                return new CardStatusResult { Success = false, Error = "Card not found" };
            }

            var hasVaultBinding = await _dbContext.VaultInstrumentBindings
                .AnyAsync(b => b.IssuedCardId == card.Id && b.BindingState == VaultBindingState.ACTIVE_BOUND);

            var hasVirtualMirror = await _dbContext.VirtualCardMirrors
                .AnyAsync(m => m.IssuedCardId == card.Id && m.TokenStatus == VirtualCardTokenStatus.ACTIVE);

            return new CardStatusResult
            {
                Success = true,
                ExternalCardId = externalCardId,
                LifecycleStatus = card.LifecycleStatus,
                ActivationStatus = card.ActivationStatus,
                PinStatus = card.PinStatus,
                CvvStatus = card.CvvStatus,
                HasVaultBinding = hasVaultBinding,
                HasVirtualMirror = hasVirtualMirror
            };
        }

        public async Task<CardDetailsResult> GetCardDetailsAsync(string externalCardId)
        {
            var card = await _dbContext.IssuedCards
                .Include(c => c.LimitsProfile)
                .Include(c => c.VaultBindings)
                .Include(c => c.VirtualMirrors)
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(externalCardId));

            if (card == null)
            {
                return new CardDetailsResult { Success = false, Error = "Card not found" };
            }

            return new CardDetailsResult
            {
                Success = true,
                Card = card,
                LimitsProfile = card.LimitsProfile,
                VaultBindings = card.VaultBindings?.ToList() ?? new List<VaultInstrumentBindingEntity>(),
                VirtualMirrors = card.VirtualMirrors?.ToList() ?? new List<VirtualCardMirrorEntity>()
            };
        }

        private bool IsValidStatusTransition(string fromStatus, string toStatus)
        {
            return (fromStatus, toStatus) switch
            {
                (CardStockBatchStatus.RECEIVED, CardStockBatchStatus.QC_PASSED) => true,
                (CardStockBatchStatus.QC_PASSED, CardStockBatchStatus.LOCKED) => true,
                (CardStockBatchStatus.LOCKED, CardStockBatchStatus.DEPLETED) => true,
                _ => false
            };
        }

        private string GetBatchStatusEventType(string status)
        {
            return status switch
            {
                CardStockBatchStatus.QC_PASSED => CardIssuanceAuditEventType.BATCH_QC_PASSED,
                CardStockBatchStatus.LOCKED => CardIssuanceAuditEventType.BATCH_LOCKED,
                CardStockBatchStatus.DEPLETED => CardIssuanceAuditEventType.BATCH_DEPLETED,
                _ => "BATCH_STATUS_CHANGED"
            };
        }
    }

    // ============================================================================
    // Supporting Interfaces
    // ============================================================================

    public interface ICardIssuanceEventStore
    {
        Task AppendEventAsync(CardIssuanceEventBase eventData);
    }

    public interface ICardProcessorIntegration
    {
        Task<ProcessorIssuanceResult> RequestCardIssuanceAsync(ProcessorIssuanceRequest request);
        Task<ProcessorOperationResult> ActivateCardAsync(string processorCardRef, string activationCode);
        Task<ProcessorOperationResult> SuspendCardAsync(string processorCardRef, string reason);
        Task<ProcessorOperationResult> UnsuspendCardAsync(string processorCardRef);
        Task<ProcessorOperationResult> CloseCardAsync(string processorCardRef, string reason);
    }

    public interface ILickSigningService
    {
        Task<bool> ValidateSignatureAsync(string signature, long timestamp, string payload, string? variant = null);
        string ComputeHash(string signature);
    }

    public interface IAuditTrailService
    {
        Task RecordEventAsync(CardIssuanceAuditEventEntity auditEvent);
    }

    // ============================================================================
    // Request/Response Models
    // ============================================================================

    public class RegisterCardStockBatchRequest
    {
        public string Supplier { get; set; } = string.Empty;
        public string BatchRef { get; set; } = string.Empty;
        public int Quantity { get; set; }
        public string? BinRange { get; set; }
        public string? CardDesignRef { get; set; }
        public string? ChipType { get; set; }
        public bool ContactlessEnabled { get; set; } = true;
        public bool DualInterface { get; set; } = true;
        public string? SupplierInvoiceRef { get; set; }
        public string? SupplierDeliveryNote { get; set; }
        public string? WarehouseLocation { get; set; }
        public string? Notes { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{Supplier}|{BatchRef}|{Quantity}";
    }

    public class UpdateCardStockBatchStatusRequest
    {
        public long BatchId { get; set; }
        public string NewStatus { get; set; } = string.Empty;
        public string? Notes { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BatchId}|{NewStatus}";
    }

    public class ReserveCardStockItemRequest
    {
        public long BatchId { get; set; }
        public string TenantId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BatchId}|{TenantId}";
    }

    public class IssueCardRequest
    {
        public string? CardholderKoreId { get; set; }
        public string CardType { get; set; } = "PHYSICAL";
        /// <summary>
        /// Card network/scheme: MASTERCARD or VISA. Defaults to MASTERCARD for backward compatibility.
        /// </summary>
        public string Scheme { get; set; } = "MASTERCARD";
        /// <summary>
        /// Product tier: WORLD_ELITE, INFINITE, BLACK, etc. Defaults to WORLD_ELITE.
        /// </summary>
        public string ProductTier { get; set; } = "WORLD_ELITE";
        public long? CardStockItemId { get; set; }
        public long? LimitsProfileId { get; set; }
        public string? CardholderNameEncrypted { get; set; }
        public string? BillingAddressEncrypted { get; set; }
        public string? ShippingAddressEncrypted { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }

        public string GetPayloadForSigning() => $"{CardholderKoreId}|{CardType}|{Scheme}|{ProductTier}|{CardStockItemId}";
    }

    public class ActivateCardRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string? ActivationCode { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{ActivationCode}";
    }

    public class SuspendCardRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string? InitiatedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{Reason}";
    }

    public class UnsuspendCardRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string? Reason { get; set; }
        public string? ApprovedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{Reason}";
    }

    public class CloseCardRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{Reason}";
    }

    public class ReplaceCardRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string ReplacementReason { get; set; } = string.Empty;
        public long? NewCardStockItemId { get; set; }
        public bool TransferLimits { get; set; } = true;
        public bool TransferVaultBinding { get; set; } = true;
        public string? ShippingAddressEncrypted { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{ReplacementReason}";
    }

    public class CardStockBatchResult
    {
        public bool Success { get; set; }
        public long BatchId { get; set; }
        public string BatchRef { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string? PreviousStatus { get; set; }
        public string? Error { get; set; }
    }

    public class ReserveCardStockResult
    {
        public bool Success { get; set; }
        public long ItemId { get; set; }
        public string? PhysicalSerialRef { get; set; }
        public string? ChipUid { get; set; }
        public string? Error { get; set; }
    }

    public class IssueCardResult
    {
        public bool Success { get; set; }
        public long IssuedCardId { get; set; }
        public string ExternalCardId { get; set; } = string.Empty;
        public string MaskedPan { get; set; } = string.Empty;
        public string ExpiryMmyy { get; set; } = string.Empty;
        public string LifecycleStatus { get; set; } = string.Empty;
        public string ActivationStatus { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ActivateCardResult
    {
        public bool Success { get; set; }
        public string LifecycleStatus { get; set; } = string.Empty;
        public string ActivationStatus { get; set; } = string.Empty;
        public DateTime? ActivatedAt { get; set; }
        public DateTime? DampeningWindowEndsAt { get; set; }
        public string? Error { get; set; }
    }

    public class SuspendCardResult
    {
        public bool Success { get; set; }
        public string LifecycleStatus { get; set; } = string.Empty;
        public DateTime? SuspendedAt { get; set; }
        public string? Error { get; set; }
    }

    public class UnsuspendCardResult
    {
        public bool Success { get; set; }
        public string LifecycleStatus { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class CloseCardResult
    {
        public bool Success { get; set; }
        public string LifecycleStatus { get; set; } = string.Empty;
        public DateTime? ClosedAt { get; set; }
        public string? Error { get; set; }
    }

    public class ReplaceCardResult
    {
        public bool Success { get; set; }
        public long NewIssuedCardId { get; set; }
        public string NewExternalCardId { get; set; } = string.Empty;
        public string NewMaskedPan { get; set; } = string.Empty;
        public string NewExpiryMmyy { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class CardStatusResult
    {
        public bool Success { get; set; }
        public string ExternalCardId { get; set; } = string.Empty;
        public string LifecycleStatus { get; set; } = string.Empty;
        public string ActivationStatus { get; set; } = string.Empty;
        public string PinStatus { get; set; } = string.Empty;
        public string CvvStatus { get; set; } = string.Empty;
        public bool HasVaultBinding { get; set; }
        public bool HasVirtualMirror { get; set; }
        public string? Error { get; set; }
    }

    public class CardDetailsResult
    {
        public bool Success { get; set; }
        public IssuedCardEntity? Card { get; set; }
        public LimitsProfileEntity? LimitsProfile { get; set; }
        public List<VaultInstrumentBindingEntity> VaultBindings { get; set; } = new();
        public List<VirtualCardMirrorEntity> VirtualMirrors { get; set; } = new();
        public string? Error { get; set; }
    }

    public class ProcessorIssuanceRequest
    {
        public string ProgramCode { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string? CardholderNameEncrypted { get; set; }
        public string? BillingAddressEncrypted { get; set; }
    }

    public class ProcessorIssuanceResult
    {
        public bool Success { get; set; }
        public string? ProcessorCardRef { get; set; }
        public string MaskedPan { get; set; } = string.Empty;
        public string ExpiryMmyy { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ProcessorOperationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
    }
}
