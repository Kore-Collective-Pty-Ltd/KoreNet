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

namespace Fabric.Data.Services.CardIssuance
{
    /// <summary>
    /// Production service for vault instrument binding in KoreOne Global Black Mastercard World Elite program.
    /// Binds cards to Treasury Vaults with spending controls and LICK authorization.
    /// Default: HARD_BLOCK until activation + LICK approval.
    /// </summary>
    public interface IVaultInstrumentBindingService
    {
        Task<BindCardToVaultResult> BindCardToVaultAsync(BindCardToVaultRequest request);
        Task<ActivateVaultBindingResult> ActivateVaultBindingAsync(ActivateVaultBindingRequest request);
        Task<FreezeVaultBindingResult> FreezeVaultBindingAsync(FreezeVaultBindingRequest request);
        Task<UnfreezeVaultBindingResult> UnfreezeVaultBindingAsync(UnfreezeVaultBindingRequest request);
        Task<UnbindCardFromVaultResult> UnbindCardFromVaultAsync(UnbindCardFromVaultRequest request);
        Task<VaultBindingStatusResult> GetVaultBindingStatusAsync(long bindingId);
        Task<UpdateSpendingStateResult> UpdateSpendingStateAsync(UpdateSpendingStateRequest request);
        Task<ApplyLimitsProfileResult> ApplyLimitsProfileAsync(ApplyLimitsProfileRequest request);
        Task<ConfigureAutoTopupResult> ConfigureAutoTopupAsync(ConfigureAutoTopupRequest request);
    }

    public class VaultInstrumentBindingService : IVaultInstrumentBindingService
    {
        private readonly FabricDbContext _dbContext;
        private readonly ICardIssuanceSentinelService _sentinelService;
        private readonly ICardIssuanceEventStore _eventStore;
        private readonly IVaultIntegrationService _vaultIntegration;
        private readonly ILickSigningService _lickSigning;
        private readonly IAuditTrailService _auditTrail;
        private readonly ILogger<VaultInstrumentBindingService> _logger;

        private const string PROGRAM_CODE = "KOREONE_GLOBAL_BLACK_WE";
        private const int DAMPENING_WINDOW_HOURS = 72;

        public VaultInstrumentBindingService(
            FabricDbContext dbContext,
            ICardIssuanceSentinelService sentinelService,
            ICardIssuanceEventStore eventStore,
            IVaultIntegrationService vaultIntegration,
            ILickSigningService lickSigning,
            IAuditTrailService auditTrail,
            ILogger<VaultInstrumentBindingService> logger)
        {
            _dbContext = dbContext;
            _sentinelService = sentinelService;
            _eventStore = eventStore;
            _vaultIntegration = vaultIntegration;
            _lickSigning = lickSigning;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<BindCardToVaultResult> BindCardToVaultAsync(BindCardToVaultRequest request)
        {
            _logger.LogInformation("Binding card {ExternalCardId} to vault {VaultId}", request.ExternalCardId, request.VaultId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning(), request.LickVariant))
            {
                return new BindCardToVaultResult { Success = false, Error = "LICK signature validation failed" };
            }

            var card = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.ExternalCardId));

            if (card == null)
            {
                return new BindCardToVaultResult { Success = false, Error = "Card not found" };
            }

            if (card.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED)
            {
                return new BindCardToVaultResult { Success = false, Error = "Cannot bind a closed card to vault" };
            }

            var existingBinding = await _dbContext.VaultInstrumentBindings
                .FirstOrDefaultAsync(b => b.IssuedCardId == card.Id && b.VaultId == request.VaultId && b.BindingState != VaultBindingState.UNBOUND);

            if (existingBinding != null)
            {
                return new BindCardToVaultResult { Success = false, Error = "Card is already bound to this vault" };
            }

            var vaultValidation = await _vaultIntegration.ValidateVaultAsync(request.VaultId);
            if (!vaultValidation.IsValid)
            {
                return new BindCardToVaultResult { Success = false, Error = $"Vault validation failed: {vaultValidation.Error}" };
            }

            var sentinelEvaluation = await _sentinelService.EvaluateCardOperationAsync(new CardOperationContext
            {
                OperationType = CardOperationType.VAULT_BINDING,
                ExternalCardId = request.ExternalCardId,
                HasValidLickSignature = true,
                IsCardActivated = card.ActivationStatus == IssuedCardActivationStatus.ACTIVATED
            });

            if (sentinelEvaluation.RecommendedAction == SentinelAction.BLOCK_PERMANENT)
            {
                return new BindCardToVaultResult { Success = false, Error = "Vault binding blocked by Sentinel" };
            }

            var binding = new VaultInstrumentBindingEntity
            {
                VaultId = request.VaultId,
                InstrumentType = "CARD",
                IssuedCardId = card.Id,
                BindingState = VaultBindingState.PROPOSED,
                SpendingState = VaultSpendingState.HARD_BLOCK,
                LimitsProfileId = request.LimitsProfileId,
                LiquidityDirection = request.LiquidityDirection ?? "VAULT_ONLY",
                KoreId = request.KoreId,
                AutoTopupEnabled = request.AutoTopupEnabled,
                AutoTopupThreshold = request.AutoTopupThreshold,
                AutoTopupAmount = request.AutoTopupAmount,
                AutoTopupCurrency = request.AutoTopupCurrency,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                LickSignatureTimestamp = DateTimeOffset.FromUnixTimeSeconds(request.LickTimestamp).UtcDateTime,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _dbContext.VaultInstrumentBindings.Add(binding);
            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VaultBindingProposedEvent
            {
                AggregateId = binding.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BindingId = binding.Id,
                VaultId = binding.VaultId,
                IssuedCardId = card.Id,
                KoreId = binding.KoreId,
                LiquidityDirection = binding.LiquidityDirection,
                LickSignatureHash = binding.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VAULT_BINDING_PROPOSED,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new
                {
                    binding.VaultId,
                    CardId = card.Id,
                    binding.KoreId,
                    binding.LiquidityDirection
                }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            _logger.LogInformation("Vault binding {BindingId} proposed for card {CardId} to vault {VaultId}", binding.Id, card.Id, request.VaultId);

            return new BindCardToVaultResult
            {
                Success = true,
                BindingId = binding.Id,
                BindingState = binding.BindingState,
                SpendingState = binding.SpendingState
            };
        }

        public async Task<ActivateVaultBindingResult> ActivateVaultBindingAsync(ActivateVaultBindingRequest request)
        {
            _logger.LogInformation("Activating vault binding {BindingId}", request.BindingId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning(), request.LickVariant))
            {
                return new ActivateVaultBindingResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings
                .Include(b => b.IssuedCard)
                .FirstOrDefaultAsync(b => b.Id == request.BindingId);

            if (binding == null)
            {
                return new ActivateVaultBindingResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState == VaultBindingState.ACTIVE_BOUND)
            {
                return new ActivateVaultBindingResult { Success = false, Error = "Binding is already active" };
            }

            if (binding.BindingState == VaultBindingState.UNBOUND)
            {
                return new ActivateVaultBindingResult { Success = false, Error = "Cannot activate an unbound binding" };
            }

            if (binding.IssuedCard?.ActivationStatus != IssuedCardActivationStatus.ACTIVATED)
            {
                binding.BindingState = VaultBindingState.PENDING_ACTIVATION;
                binding.UpdatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync();

                await _eventStore.AppendEventAsync(new VaultBindingPendingEvent
                {
                    AggregateId = binding.Id.ToString(),
                    PartitionKey = PROGRAM_CODE,
                    BindingId = binding.Id,
                    PendingReason = "Card not yet activated",
                    LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature)
                });

                return new ActivateVaultBindingResult
                {
                    Success = true,
                    BindingState = binding.BindingState,
                    SpendingState = binding.SpendingState,
                    Message = "Binding set to pending - card activation required"
                };
            }

            var activatedAt = DateTime.UtcNow;
            var dampeningEndsAt = activatedAt.AddHours(DAMPENING_WINDOW_HOURS);

            binding.BindingState = VaultBindingState.ACTIVE_BOUND;
            binding.SpendingState = VaultSpendingState.HARD_BLOCK;
            binding.ActivatedAt = activatedAt;
            binding.DampeningWindowEndsAt = dampeningEndsAt;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);
            binding.LickSignatureTimestamp = DateTimeOffset.FromUnixTimeSeconds(request.LickTimestamp).UtcDateTime;

            await _dbContext.SaveChangesAsync();

            await _vaultIntegration.RegisterCardInstrumentAsync(binding.VaultId, binding.IssuedCard!.ExternalCardId.ToString());

            await _eventStore.AppendEventAsync(new VaultBindingActivatedEvent
            {
                AggregateId = binding.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BindingId = binding.Id,
                ActivatedAt = activatedAt,
                DampeningWindowEndsAt = dampeningEndsAt,
                SpendingState = binding.SpendingState,
                LickSignatureHash = binding.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VAULT_BINDING_ACTIVATED,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { BindingState = VaultBindingState.PROPOSED }),
                NewStateJson = JsonSerializer.Serialize(new { binding.BindingState, binding.SpendingState }),
                PayloadJson = JsonSerializer.Serialize(new { ActivatedAt = activatedAt, DampeningEndsAt = dampeningEndsAt }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            _logger.LogInformation("Vault binding {BindingId} activated. Dampening window ends at {DampeningEndsAt}", binding.Id, dampeningEndsAt);

            return new ActivateVaultBindingResult
            {
                Success = true,
                BindingState = binding.BindingState,
                SpendingState = binding.SpendingState,
                ActivatedAt = activatedAt,
                DampeningWindowEndsAt = dampeningEndsAt
            };
        }

        public async Task<FreezeVaultBindingResult> FreezeVaultBindingAsync(FreezeVaultBindingRequest request)
        {
            _logger.LogInformation("Freezing vault binding {BindingId}: {Reason}", request.BindingId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new FreezeVaultBindingResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings.FindAsync(request.BindingId);
            if (binding == null)
            {
                return new FreezeVaultBindingResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState == VaultBindingState.FROZEN)
            {
                return new FreezeVaultBindingResult { Success = false, Error = "Binding is already frozen" };
            }

            if (binding.BindingState == VaultBindingState.UNBOUND)
            {
                return new FreezeVaultBindingResult { Success = false, Error = "Cannot freeze an unbound binding" };
            }

            var previousState = binding.BindingState;
            var frozenAt = DateTime.UtcNow;

            binding.BindingState = VaultBindingState.FROZEN;
            binding.SpendingState = VaultSpendingState.HARD_BLOCK;
            binding.FrozenAt = frozenAt;
            binding.FreezeReason = request.Reason;
            binding.SentinelAlertId = request.SentinelAlertId;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VaultBindingFrozenEvent
            {
                AggregateId = binding.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BindingId = binding.Id,
                FreezeReason = request.Reason,
                FreezeInitiatedBy = request.InitiatedBy,
                SentinelAlertId = request.SentinelAlertId,
                FrozenAt = frozenAt,
                LickSignatureHash = binding.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VAULT_BINDING_FROZEN,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { BindingState = previousState }),
                NewStateJson = JsonSerializer.Serialize(new { binding.BindingState, binding.SpendingState }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.InitiatedBy, request.SentinelAlertId }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new FreezeVaultBindingResult
            {
                Success = true,
                BindingState = binding.BindingState,
                SpendingState = binding.SpendingState,
                FrozenAt = frozenAt
            };
        }

        public async Task<UnfreezeVaultBindingResult> UnfreezeVaultBindingAsync(UnfreezeVaultBindingRequest request)
        {
            _logger.LogInformation("Unfreezing vault binding {BindingId}", request.BindingId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new UnfreezeVaultBindingResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings
                .Include(b => b.IssuedCard)
                .FirstOrDefaultAsync(b => b.Id == request.BindingId);

            if (binding == null)
            {
                return new UnfreezeVaultBindingResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState != VaultBindingState.FROZEN)
            {
                return new UnfreezeVaultBindingResult { Success = false, Error = "Binding is not frozen" };
            }

            if (binding.IssuedCard?.LifecycleStatus == IssuedCardLifecycleStatus.SUSPENDED ||
                binding.IssuedCard?.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED)
            {
                return new UnfreezeVaultBindingResult { Success = false, Error = "Cannot unfreeze binding for suspended or closed card" };
            }

            binding.BindingState = VaultBindingState.ACTIVE_BOUND;
            binding.FrozenAt = null;
            binding.FreezeReason = null;
            binding.SentinelAlertId = null;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VaultBindingUnfrozenEvent
            {
                AggregateId = binding.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BindingId = binding.Id,
                UnfreezeReason = request.Reason,
                ApprovedBy = request.ApprovedBy,
                LickSignatureHash = binding.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VAULT_BINDING_UNFROZEN,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { BindingState = VaultBindingState.FROZEN }),
                NewStateJson = JsonSerializer.Serialize(new { binding.BindingState }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.ApprovedBy }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new UnfreezeVaultBindingResult
            {
                Success = true,
                BindingState = binding.BindingState,
                SpendingState = binding.SpendingState
            };
        }

        public async Task<UnbindCardFromVaultResult> UnbindCardFromVaultAsync(UnbindCardFromVaultRequest request)
        {
            _logger.LogInformation("Unbinding card from vault, binding {BindingId}: {Reason}", request.BindingId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new UnbindCardFromVaultResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings
                .Include(b => b.IssuedCard)
                .FirstOrDefaultAsync(b => b.Id == request.BindingId);

            if (binding == null)
            {
                return new UnbindCardFromVaultResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState == VaultBindingState.UNBOUND)
            {
                return new UnbindCardFromVaultResult { Success = false, Error = "Binding is already unbound" };
            }

            var previousState = binding.BindingState;
            var unboundAt = DateTime.UtcNow;

            binding.BindingState = VaultBindingState.UNBOUND;
            binding.SpendingState = VaultSpendingState.HARD_BLOCK;
            binding.UnboundAt = unboundAt;
            binding.UnbindReason = request.Reason;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            if (binding.IssuedCard != null)
            {
                await _vaultIntegration.UnregisterCardInstrumentAsync(binding.VaultId, binding.IssuedCard.ExternalCardId.ToString());
            }

            await _eventStore.AppendEventAsync(new VaultBindingUnboundEvent
            {
                AggregateId = binding.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                BindingId = binding.Id,
                UnbindReason = request.Reason,
                UnboundAt = unboundAt,
                LickSignatureHash = binding.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VAULT_BINDING_UNBOUND,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { BindingState = previousState }),
                NewStateJson = JsonSerializer.Serialize(new { binding.BindingState }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, request.RequestedBy }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new UnbindCardFromVaultResult
            {
                Success = true,
                BindingState = binding.BindingState,
                UnboundAt = unboundAt
            };
        }

        public async Task<VaultBindingStatusResult> GetVaultBindingStatusAsync(long bindingId)
        {
            var binding = await _dbContext.VaultInstrumentBindings
                .Include(b => b.IssuedCard)
                .Include(b => b.LimitsProfile)
                .FirstOrDefaultAsync(b => b.Id == bindingId);

            if (binding == null)
            {
                return new VaultBindingStatusResult { Success = false, Error = "Binding not found" };
            }

            var isDampeningActive = binding.DampeningWindowEndsAt.HasValue && DateTime.UtcNow < binding.DampeningWindowEndsAt.Value;

            return new VaultBindingStatusResult
            {
                Success = true,
                BindingId = binding.Id,
                VaultId = binding.VaultId,
                BindingState = binding.BindingState,
                SpendingState = binding.SpendingState,
                LiquidityDirection = binding.LiquidityDirection,
                IsDampeningActive = isDampeningActive,
                DampeningEndsAt = binding.DampeningWindowEndsAt,
                ActivatedAt = binding.ActivatedAt,
                FrozenAt = binding.FrozenAt,
                FreezeReason = binding.FreezeReason,
                CardLifecycleStatus = binding.IssuedCard?.LifecycleStatus,
                LimitsProfile = binding.LimitsProfile
            };
        }

        public async Task<UpdateSpendingStateResult> UpdateSpendingStateAsync(UpdateSpendingStateRequest request)
        {
            _logger.LogInformation("Updating spending state for binding {BindingId} to {NewState}", request.BindingId, request.NewSpendingState);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new UpdateSpendingStateResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings.FindAsync(request.BindingId);
            if (binding == null)
            {
                return new UpdateSpendingStateResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState != VaultBindingState.ACTIVE_BOUND)
            {
                return new UpdateSpendingStateResult { Success = false, Error = "Can only update spending state for active bindings" };
            }

            var isDampeningActive = binding.DampeningWindowEndsAt.HasValue && DateTime.UtcNow < binding.DampeningWindowEndsAt.Value;
            if (isDampeningActive && request.NewSpendingState == VaultSpendingState.ALLOW)
            {
                return new UpdateSpendingStateResult { Success = false, Error = "Cannot set ALLOW spending state during dampening window" };
            }

            var previousState = binding.SpendingState;
            binding.SpendingState = request.NewSpendingState;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.SPENDING_STATE_UPDATED,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { SpendingState = previousState }),
                NewStateJson = JsonSerializer.Serialize(new { binding.SpendingState }),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new UpdateSpendingStateResult
            {
                Success = true,
                SpendingState = binding.SpendingState,
                PreviousSpendingState = previousState
            };
        }

        public async Task<ApplyLimitsProfileResult> ApplyLimitsProfileAsync(ApplyLimitsProfileRequest request)
        {
            _logger.LogInformation("Applying limits profile {LimitsProfileId} to binding {BindingId}", request.LimitsProfileId, request.BindingId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ApplyLimitsProfileResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings.FindAsync(request.BindingId);
            if (binding == null)
            {
                return new ApplyLimitsProfileResult { Success = false, Error = "Binding not found" };
            }

            var limitsProfile = await _dbContext.LimitsProfiles.FindAsync(request.LimitsProfileId);
            if (limitsProfile == null)
            {
                return new ApplyLimitsProfileResult { Success = false, Error = "Limits profile not found" };
            }

            if (!limitsProfile.IsActive)
            {
                return new ApplyLimitsProfileResult { Success = false, Error = "Limits profile is not active" };
            }

            var previousProfileId = binding.LimitsProfileId;
            binding.LimitsProfileId = request.LimitsProfileId;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.LIMITS_PROFILE_APPLIED,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PreviousStateJson = JsonSerializer.Serialize(new { LimitsProfileId = previousProfileId }),
                NewStateJson = JsonSerializer.Serialize(new { binding.LimitsProfileId }),
                PayloadJson = JsonSerializer.Serialize(new { ProfileName = limitsProfile.ProfileName }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new ApplyLimitsProfileResult
            {
                Success = true,
                LimitsProfileId = binding.LimitsProfileId,
                ProfileName = limitsProfile.ProfileName
            };
        }

        public async Task<ConfigureAutoTopupResult> ConfigureAutoTopupAsync(ConfigureAutoTopupRequest request)
        {
            _logger.LogInformation("Configuring auto-topup for binding {BindingId}", request.BindingId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ConfigureAutoTopupResult { Success = false, Error = "LICK signature validation failed" };
            }

            var binding = await _dbContext.VaultInstrumentBindings.FindAsync(request.BindingId);
            if (binding == null)
            {
                return new ConfigureAutoTopupResult { Success = false, Error = "Binding not found" };
            }

            if (binding.BindingState != VaultBindingState.ACTIVE_BOUND)
            {
                return new ConfigureAutoTopupResult { Success = false, Error = "Can only configure auto-topup for active bindings" };
            }

            binding.AutoTopupEnabled = request.Enabled;
            binding.AutoTopupThreshold = request.Threshold;
            binding.AutoTopupAmount = request.Amount;
            binding.AutoTopupCurrency = request.Currency;
            binding.UpdatedAt = DateTime.UtcNow;
            binding.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.AUTO_TOPUP_CONFIGURED,
                SubjectType = CardIssuanceAuditSubjectType.VAULT_INSTRUMENT_BINDING,
                SubjectId = binding.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new
                {
                    request.Enabled,
                    request.Threshold,
                    request.Amount,
                    request.Currency
                }),
                LickSignatureHash = binding.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new ConfigureAutoTopupResult
            {
                Success = true,
                AutoTopupEnabled = binding.AutoTopupEnabled,
                AutoTopupThreshold = binding.AutoTopupThreshold,
                AutoTopupAmount = binding.AutoTopupAmount,
                AutoTopupCurrency = binding.AutoTopupCurrency
            };
        }
    }

    // ============================================================================
    // Supporting Interfaces
    // ============================================================================

    public interface IVaultIntegrationService
    {
        Task<VaultValidationResult> ValidateVaultAsync(string vaultId);
        Task RegisterCardInstrumentAsync(string vaultId, string externalCardId);
        Task UnregisterCardInstrumentAsync(string vaultId, string externalCardId);
    }

    // ============================================================================
    // Request/Response Models
    // ============================================================================

    public class BindCardToVaultRequest
    {
        public string ExternalCardId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public long? LimitsProfileId { get; set; }
        public string? LiquidityDirection { get; set; }
        public bool AutoTopupEnabled { get; set; }
        public decimal? AutoTopupThreshold { get; set; }
        public decimal? AutoTopupAmount { get; set; }
        public string? AutoTopupCurrency { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }

        public string GetPayloadForSigning() => $"{ExternalCardId}|{VaultId}|{KoreId}";
    }

    public class ActivateVaultBindingRequest
    {
        public long BindingId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }
        public string? LickVariant { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}";
    }

    public class FreezeVaultBindingRequest
    {
        public long BindingId { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string? InitiatedBy { get; set; }
        public string? SentinelAlertId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{Reason}";
    }

    public class UnfreezeVaultBindingRequest
    {
        public long BindingId { get; set; }
        public string? Reason { get; set; }
        public string? ApprovedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{Reason}";
    }

    public class UnbindCardFromVaultRequest
    {
        public long BindingId { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string? RequestedBy { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{Reason}";
    }

    public class UpdateSpendingStateRequest
    {
        public long BindingId { get; set; }
        public string NewSpendingState { get; set; } = string.Empty;
        public string? Reason { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{NewSpendingState}";
    }

    public class ApplyLimitsProfileRequest
    {
        public long BindingId { get; set; }
        public long LimitsProfileId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{LimitsProfileId}";
    }

    public class ConfigureAutoTopupRequest
    {
        public long BindingId { get; set; }
        public bool Enabled { get; set; }
        public decimal? Threshold { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{BindingId}|{Enabled}|{Threshold}|{Amount}";
    }

    public class BindCardToVaultResult
    {
        public bool Success { get; set; }
        public long BindingId { get; set; }
        public string BindingState { get; set; } = string.Empty;
        public string SpendingState { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ActivateVaultBindingResult
    {
        public bool Success { get; set; }
        public string BindingState { get; set; } = string.Empty;
        public string SpendingState { get; set; } = string.Empty;
        public DateTime? ActivatedAt { get; set; }
        public DateTime? DampeningWindowEndsAt { get; set; }
        public string? Message { get; set; }
        public string? Error { get; set; }
    }

    public class FreezeVaultBindingResult
    {
        public bool Success { get; set; }
        public string BindingState { get; set; } = string.Empty;
        public string SpendingState { get; set; } = string.Empty;
        public DateTime? FrozenAt { get; set; }
        public string? Error { get; set; }
    }

    public class UnfreezeVaultBindingResult
    {
        public bool Success { get; set; }
        public string BindingState { get; set; } = string.Empty;
        public string SpendingState { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class UnbindCardFromVaultResult
    {
        public bool Success { get; set; }
        public string BindingState { get; set; } = string.Empty;
        public DateTime? UnboundAt { get; set; }
        public string? Error { get; set; }
    }

    public class VaultBindingStatusResult
    {
        public bool Success { get; set; }
        public long BindingId { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string BindingState { get; set; } = string.Empty;
        public string SpendingState { get; set; } = string.Empty;
        public string LiquidityDirection { get; set; } = string.Empty;
        public bool IsDampeningActive { get; set; }
        public DateTime? DampeningEndsAt { get; set; }
        public DateTime? ActivatedAt { get; set; }
        public DateTime? FrozenAt { get; set; }
        public string? FreezeReason { get; set; }
        public string? CardLifecycleStatus { get; set; }
        public LimitsProfileEntity? LimitsProfile { get; set; }
        public string? Error { get; set; }
    }

    public class UpdateSpendingStateResult
    {
        public bool Success { get; set; }
        public string SpendingState { get; set; } = string.Empty;
        public string PreviousSpendingState { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ApplyLimitsProfileResult
    {
        public bool Success { get; set; }
        public long? LimitsProfileId { get; set; }
        public string? ProfileName { get; set; }
        public string? Error { get; set; }
    }

    public class ConfigureAutoTopupResult
    {
        public bool Success { get; set; }
        public bool AutoTopupEnabled { get; set; }
        public decimal? AutoTopupThreshold { get; set; }
        public decimal? AutoTopupAmount { get; set; }
        public string? AutoTopupCurrency { get; set; }
        public string? Error { get; set; }
    }

    public class VaultValidationResult
    {
        public bool IsValid { get; set; }
        public string? Error { get; set; }
    }
}
