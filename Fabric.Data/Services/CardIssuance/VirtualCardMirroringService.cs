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
    /// Production service for virtual card mirroring in KoreOne Global Black Mastercard World Elite program.
    /// Virtual cards are first-class instruments that mirror physical cards.
    /// Supports wallet provisioning (Apple Pay, Google Pay, Samsung Pay).
    /// </summary>
    public interface IVirtualCardMirroringService
    {
        Task<CreateVirtualCardResult> CreateVirtualCardAsync(CreateVirtualCardRequest request);
        Task<ProvisionToWalletResult> ProvisionToWalletAsync(ProvisionToWalletRequest request);
        Task<SuspendVirtualTokenResult> SuspendVirtualTokenAsync(SuspendVirtualTokenRequest request);
        Task<ReactivateVirtualTokenResult> ReactivateVirtualTokenAsync(ReactivateVirtualTokenRequest request);
        Task<DeactivateVirtualTokenResult> DeactivateVirtualTokenAsync(DeactivateVirtualTokenRequest request);
        Task<MirrorGroupStatusResult> GetMirrorGroupStatusAsync(string mirrorGroupId);
        Task<MergeToMirrorGroupResult> MergePhysicalToMirrorGroupAsync(MergeToMirrorGroupRequest request);
    }

    public class VirtualCardMirroringService : IVirtualCardMirroringService
    {
        private readonly FabricDbContext _dbContext;
        private readonly ICardIssuanceSentinelService _sentinelService;
        private readonly ICardIssuanceEventStore _eventStore;
        private readonly IWalletProvisioningIntegration _walletProvisioning;
        private readonly ILickSigningService _lickSigning;
        private readonly IAuditTrailService _auditTrail;
        private readonly ILogger<VirtualCardMirroringService> _logger;

        private const string PROGRAM_CODE = "KOREONE_GLOBAL_BLACK_WE";

        public VirtualCardMirroringService(
            FabricDbContext dbContext,
            ICardIssuanceSentinelService sentinelService,
            ICardIssuanceEventStore eventStore,
            IWalletProvisioningIntegration walletProvisioning,
            ILickSigningService lickSigning,
            IAuditTrailService auditTrail,
            ILogger<VirtualCardMirroringService> logger)
        {
            _dbContext = dbContext;
            _sentinelService = sentinelService;
            _eventStore = eventStore;
            _walletProvisioning = walletProvisioning;
            _lickSigning = lickSigning;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<CreateVirtualCardResult> CreateVirtualCardAsync(CreateVirtualCardRequest request)
        {
            _logger.LogInformation("Creating virtual card for physical card {ExternalCardId}", request.PhysicalCardExternalId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new CreateVirtualCardResult { Success = false, Error = "LICK signature validation failed" };
            }

            var physicalCard = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.ExternalCardId == Guid.Parse(request.PhysicalCardExternalId));

            if (physicalCard == null)
            {
                return new CreateVirtualCardResult { Success = false, Error = "Physical card not found" };
            }

            if (physicalCard.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED)
            {
                return new CreateVirtualCardResult { Success = false, Error = "Cannot create virtual card for closed physical card" };
            }

            var sentinelEvaluation = await _sentinelService.EvaluateCardOperationAsync(new CardOperationContext
            {
                OperationType = CardOperationType.VIRTUAL_CARD_CREATION,
                ExternalCardId = request.PhysicalCardExternalId,
                HasValidLickSignature = true
            });

            if (sentinelEvaluation.RecommendedAction == SentinelAction.BLOCK_PERMANENT)
            {
                return new CreateVirtualCardResult { Success = false, Error = "Virtual card creation blocked by Sentinel" };
            }

            var mirrorGroupId = physicalCard.MirrorGroupId ?? new Guid(RandomNumberGenerator.GetBytes(16));

            if (!physicalCard.MirrorGroupId.HasValue)
            {
                physicalCard.MirrorGroupId = mirrorGroupId;
                physicalCard.UpdatedAt = DateTime.UtcNow;
            }

            var virtualMirror = new VirtualCardMirrorEntity
            {
                MirrorGroupId = mirrorGroupId,
                IssuedCardId = physicalCard.Id,
                WalletProvisioningState = VirtualCardWalletProvisioningState.NOT_PROVISIONED,
                MirrorState = physicalCard.ActivationStatus == IssuedCardActivationStatus.ACTIVATED
                    ? VirtualCardMirrorState.BOTH
                    : VirtualCardMirrorState.VIRTUAL_ONLY,
                TokenStatus = VirtualCardTokenStatus.REQUESTED,
                WalletProvider = request.WalletProvider,
                WalletAccountId = request.WalletAccountId,
                DeviceType = request.DeviceType,
                DeviceName = request.DeviceName,
                DeviceId = request.DeviceId,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _dbContext.VirtualCardMirrors.Add(virtualMirror);
            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VirtualCardCreatedEvent
            {
                AggregateId = virtualMirror.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                VirtualMirrorId = virtualMirror.Id,
                MirrorGroupId = mirrorGroupId,
                IssuedCardId = physicalCard.Id,
                WalletProvider = request.WalletProvider,
                DeviceType = request.DeviceType,
                LickSignatureHash = virtualMirror.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VIRTUAL_CARD_CREATED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = virtualMirror.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new
                {
                    virtualMirror.MirrorGroupId,
                    PhysicalCardId = physicalCard.Id,
                    request.WalletProvider,
                    request.DeviceType
                }),
                LickSignatureHash = virtualMirror.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            _logger.LogInformation("Virtual card {VirtualMirrorId} created in mirror group {MirrorGroupId}", virtualMirror.Id, mirrorGroupId);

            return new CreateVirtualCardResult
            {
                Success = true,
                VirtualMirrorId = virtualMirror.Id,
                MirrorGroupId = mirrorGroupId.ToString(),
                MirrorState = virtualMirror.MirrorState,
                TokenStatus = virtualMirror.TokenStatus
            };
        }

        public async Task<ProvisionToWalletResult> ProvisionToWalletAsync(ProvisionToWalletRequest request)
        {
            _logger.LogInformation("Provisioning virtual card {VirtualMirrorId} to wallet {WalletProvider}", request.VirtualMirrorId, request.WalletProvider);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ProvisionToWalletResult { Success = false, Error = "LICK signature validation failed" };
            }

            var virtualMirror = await _dbContext.VirtualCardMirrors
                .Include(m => m.IssuedCard)
                .FirstOrDefaultAsync(m => m.Id == request.VirtualMirrorId);

            if (virtualMirror == null)
            {
                return new ProvisionToWalletResult { Success = false, Error = "Virtual mirror not found" };
            }

            if (virtualMirror.TokenStatus == VirtualCardTokenStatus.ACTIVE)
            {
                return new ProvisionToWalletResult { Success = false, Error = "Virtual card is already provisioned" };
            }

            if (virtualMirror.IssuedCard?.LifecycleStatus == IssuedCardLifecycleStatus.CLOSED ||
                virtualMirror.IssuedCard?.LifecycleStatus == IssuedCardLifecycleStatus.SUSPENDED)
            {
                return new ProvisionToWalletResult { Success = false, Error = "Cannot provision virtual card for suspended or closed physical card" };
            }

            var provisioningResult = await _walletProvisioning.ProvisionAsync(new WalletProvisioningRequest
            {
                ProcessorCardRef = virtualMirror.IssuedCard?.ProcessorCardRef ?? string.Empty,
                WalletProvider = request.WalletProvider,
                WalletAccountId = request.WalletAccountId,
                DeviceId = request.DeviceId,
                ActivationData = request.ActivationData
            });

            if (!provisioningResult.Success)
            {
                return new ProvisionToWalletResult { Success = false, Error = $"Wallet provisioning failed: {provisioningResult.Error}" };
            }

            virtualMirror.WalletProvisioningState = VirtualCardWalletProvisioningState.PROVISIONED;
            virtualMirror.TokenStatus = VirtualCardTokenStatus.ACTIVE;
            virtualMirror.VirtualTokenRef = provisioningResult.TokenRef;
            virtualMirror.TokenReferenceId = provisioningResult.TokenReferenceId;
            virtualMirror.TokenExpiryMmyy = provisioningResult.TokenExpiryMmyy;
            virtualMirror.LastFourDpan = provisioningResult.LastFourDpan;
            virtualMirror.WalletProvider = request.WalletProvider;
            virtualMirror.WalletAccountId = request.WalletAccountId;
            virtualMirror.ProvisionedAt = DateTime.UtcNow;
            virtualMirror.ActivatedAt = DateTime.UtcNow;
            virtualMirror.UpdatedAt = DateTime.UtcNow;
            virtualMirror.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VirtualCardProvisionedEvent
            {
                AggregateId = virtualMirror.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                VirtualMirrorId = virtualMirror.Id,
                TokenReferenceId = virtualMirror.TokenReferenceId,
                LastFourDpan = virtualMirror.LastFourDpan,
                ProvisionedAt = virtualMirror.ProvisionedAt!.Value,
                LickSignatureHash = virtualMirror.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VIRTUAL_CARD_PROVISIONED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = virtualMirror.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new
                {
                    request.WalletProvider,
                    virtualMirror.LastFourDpan,
                    virtualMirror.ProvisionedAt
                }),
                LickSignatureHash = virtualMirror.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new ProvisionToWalletResult
            {
                Success = true,
                TokenStatus = virtualMirror.TokenStatus,
                LastFourDpan = virtualMirror.LastFourDpan,
                ProvisionedAt = virtualMirror.ProvisionedAt
            };
        }

        public async Task<SuspendVirtualTokenResult> SuspendVirtualTokenAsync(SuspendVirtualTokenRequest request)
        {
            _logger.LogInformation("Suspending virtual token {VirtualMirrorId}: {Reason}", request.VirtualMirrorId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new SuspendVirtualTokenResult { Success = false, Error = "LICK signature validation failed" };
            }

            var virtualMirror = await _dbContext.VirtualCardMirrors.FindAsync(request.VirtualMirrorId);
            if (virtualMirror == null)
            {
                return new SuspendVirtualTokenResult { Success = false, Error = "Virtual mirror not found" };
            }

            if (virtualMirror.TokenStatus != VirtualCardTokenStatus.ACTIVE)
            {
                return new SuspendVirtualTokenResult { Success = false, Error = "Virtual token is not active" };
            }

            var suspendResult = await _walletProvisioning.SuspendTokenAsync(virtualMirror.VirtualTokenRef!, request.Reason);
            if (!suspendResult.Success)
            {
                return new SuspendVirtualTokenResult { Success = false, Error = $"Token suspension failed: {suspendResult.Error}" };
            }

            virtualMirror.TokenStatus = VirtualCardTokenStatus.SUSPENDED;
            virtualMirror.SuspendedAt = DateTime.UtcNow;
            virtualMirror.UpdatedAt = DateTime.UtcNow;
            virtualMirror.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VirtualCardSuspendedEvent
            {
                AggregateId = virtualMirror.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                VirtualMirrorId = virtualMirror.Id,
                Reason = request.Reason,
                SuspendedAt = virtualMirror.SuspendedAt!.Value,
                LickSignatureHash = virtualMirror.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VIRTUAL_TOKEN_SUSPENDED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = virtualMirror.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, virtualMirror.SuspendedAt }),
                LickSignatureHash = virtualMirror.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new SuspendVirtualTokenResult
            {
                Success = true,
                TokenStatus = virtualMirror.TokenStatus,
                SuspendedAt = virtualMirror.SuspendedAt
            };
        }

        public async Task<ReactivateVirtualTokenResult> ReactivateVirtualTokenAsync(ReactivateVirtualTokenRequest request)
        {
            _logger.LogInformation("Reactivating virtual token {VirtualMirrorId}", request.VirtualMirrorId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new ReactivateVirtualTokenResult { Success = false, Error = "LICK signature validation failed" };
            }

            var virtualMirror = await _dbContext.VirtualCardMirrors
                .Include(m => m.IssuedCard)
                .FirstOrDefaultAsync(m => m.Id == request.VirtualMirrorId);

            if (virtualMirror == null)
            {
                return new ReactivateVirtualTokenResult { Success = false, Error = "Virtual mirror not found" };
            }

            if (virtualMirror.TokenStatus != VirtualCardTokenStatus.SUSPENDED)
            {
                return new ReactivateVirtualTokenResult { Success = false, Error = "Virtual token is not suspended" };
            }

            if (virtualMirror.IssuedCard?.LifecycleStatus != IssuedCardLifecycleStatus.ACTIVE)
            {
                return new ReactivateVirtualTokenResult { Success = false, Error = "Cannot reactivate virtual token when physical card is not active" };
            }

            var reactivateResult = await _walletProvisioning.ReactivateTokenAsync(virtualMirror.VirtualTokenRef!);
            if (!reactivateResult.Success)
            {
                return new ReactivateVirtualTokenResult { Success = false, Error = $"Token reactivation failed: {reactivateResult.Error}" };
            }

            virtualMirror.TokenStatus = VirtualCardTokenStatus.ACTIVE;
            virtualMirror.SuspendedAt = null;
            virtualMirror.UpdatedAt = DateTime.UtcNow;
            virtualMirror.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VIRTUAL_TOKEN_REACTIVATED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = virtualMirror.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason }),
                LickSignatureHash = virtualMirror.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new ReactivateVirtualTokenResult
            {
                Success = true,
                TokenStatus = virtualMirror.TokenStatus
            };
        }

        public async Task<DeactivateVirtualTokenResult> DeactivateVirtualTokenAsync(DeactivateVirtualTokenRequest request)
        {
            _logger.LogInformation("Deactivating virtual token {VirtualMirrorId}: {Reason}", request.VirtualMirrorId, request.Reason);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new DeactivateVirtualTokenResult { Success = false, Error = "LICK signature validation failed" };
            }

            var virtualMirror = await _dbContext.VirtualCardMirrors.FindAsync(request.VirtualMirrorId);
            if (virtualMirror == null)
            {
                return new DeactivateVirtualTokenResult { Success = false, Error = "Virtual mirror not found" };
            }

            if (virtualMirror.TokenStatus == VirtualCardTokenStatus.DEACTIVATED)
            {
                return new DeactivateVirtualTokenResult { Success = false, Error = "Virtual token is already deactivated" };
            }

            if (!string.IsNullOrEmpty(virtualMirror.VirtualTokenRef))
            {
                var deactivateResult = await _walletProvisioning.DeactivateTokenAsync(virtualMirror.VirtualTokenRef, request.Reason);
                if (!deactivateResult.Success)
                {
                    _logger.LogWarning("Token deactivation at processor failed: {Error}", deactivateResult.Error);
                }
            }

            virtualMirror.TokenStatus = VirtualCardTokenStatus.DEACTIVATED;
            virtualMirror.DeactivatedAt = DateTime.UtcNow;
            virtualMirror.UpdatedAt = DateTime.UtcNow;
            virtualMirror.LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature);

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new VirtualCardDeactivatedEvent
            {
                AggregateId = virtualMirror.Id.ToString(),
                PartitionKey = PROGRAM_CODE,
                VirtualMirrorId = virtualMirror.Id,
                Reason = request.Reason,
                DeactivatedAt = virtualMirror.DeactivatedAt!.Value,
                LickSignatureHash = virtualMirror.LickSignatureHash
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.VIRTUAL_TOKEN_DEACTIVATED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = virtualMirror.Id.ToString(),
                PayloadJson = JsonSerializer.Serialize(new { request.Reason, virtualMirror.DeactivatedAt }),
                LickSignatureHash = virtualMirror.LickSignatureHash,
                ProgramCode = PROGRAM_CODE
            });

            return new DeactivateVirtualTokenResult
            {
                Success = true,
                TokenStatus = virtualMirror.TokenStatus,
                DeactivatedAt = virtualMirror.DeactivatedAt
            };
        }

        public async Task<MirrorGroupStatusResult> GetMirrorGroupStatusAsync(string mirrorGroupId)
        {
            var mirrorGroupGuid = Guid.Parse(mirrorGroupId);

            var physicalCard = await _dbContext.IssuedCards
                .FirstOrDefaultAsync(c => c.MirrorGroupId == mirrorGroupGuid);

            var virtualMirrors = await _dbContext.VirtualCardMirrors
                .Where(m => m.MirrorGroupId == mirrorGroupGuid)
                .ToListAsync();

            if (physicalCard == null && !virtualMirrors.Any())
            {
                return new MirrorGroupStatusResult { Success = false, Error = "Mirror group not found" };
            }

            var mirrorState = DetermineMirrorState(physicalCard, virtualMirrors);

            return new MirrorGroupStatusResult
            {
                Success = true,
                MirrorGroupId = mirrorGroupId,
                MirrorState = mirrorState,
                PhysicalCardId = physicalCard?.Id,
                PhysicalCardStatus = physicalCard?.LifecycleStatus,
                VirtualMirrors = virtualMirrors.Select(m => new VirtualMirrorInfo
                {
                    VirtualMirrorId = m.Id,
                    TokenStatus = m.TokenStatus,
                    WalletProvider = m.WalletProvider,
                    LastFourDpan = m.LastFourDpan,
                    DeviceType = m.DeviceType
                }).ToList()
            };
        }

        public async Task<MergeToMirrorGroupResult> MergePhysicalToMirrorGroupAsync(MergeToMirrorGroupRequest request)
        {
            _logger.LogInformation("Merging physical card {PhysicalCardId} to mirror group {MirrorGroupId}", request.PhysicalCardId, request.MirrorGroupId);

            if (!await _lickSigning.ValidateSignatureAsync(request.LickSignature, request.LickTimestamp, request.GetPayloadForSigning()))
            {
                return new MergeToMirrorGroupResult { Success = false, Error = "LICK signature validation failed" };
            }

            var physicalCard = await _dbContext.IssuedCards.FindAsync(request.PhysicalCardId);
            if (physicalCard == null)
            {
                return new MergeToMirrorGroupResult { Success = false, Error = "Physical card not found" };
            }

            var mirrorGroupGuid = Guid.Parse(request.MirrorGroupId);
            var virtualMirrors = await _dbContext.VirtualCardMirrors
                .Where(m => m.MirrorGroupId == mirrorGroupGuid)
                .ToListAsync();

            if (!virtualMirrors.Any())
            {
                return new MergeToMirrorGroupResult { Success = false, Error = "Mirror group has no virtual cards" };
            }

            physicalCard.MirrorGroupId = mirrorGroupGuid;
            physicalCard.UpdatedAt = DateTime.UtcNow;

            foreach (var mirror in virtualMirrors)
            {
                mirror.IssuedCardId = physicalCard.Id;
                mirror.MirrorState = VirtualCardMirrorState.BOTH;
                mirror.UpdatedAt = DateTime.UtcNow;
            }

            await _dbContext.SaveChangesAsync();

            await _eventStore.AppendEventAsync(new MirrorGroupMergedEvent
            {
                AggregateId = request.MirrorGroupId,
                PartitionKey = PROGRAM_CODE,
                MirrorGroupId = mirrorGroupGuid,
                PhysicalCardId = physicalCard.Id,
                VirtualCardId = virtualMirrors.First().Id,
                NewMirrorState = VirtualCardMirrorState.BOTH,
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature)
            });

            await _auditTrail.RecordEventAsync(new CardIssuanceAuditEventEntity
            {
                EventType = CardIssuanceAuditEventType.MIRROR_GROUP_MERGED,
                SubjectType = CardIssuanceAuditSubjectType.VIRTUAL_CARD_MIRROR,
                SubjectId = request.MirrorGroupId,
                PayloadJson = JsonSerializer.Serialize(new
                {
                    PhysicalCardId = physicalCard.Id,
                    VirtualMirrorCount = virtualMirrors.Count
                }),
                LickSignatureHash = _lickSigning.ComputeHash(request.LickSignature),
                ProgramCode = PROGRAM_CODE
            });

            return new MergeToMirrorGroupResult
            {
                Success = true,
                MirrorState = VirtualCardMirrorState.BOTH,
                VirtualMirrorsUpdated = virtualMirrors.Count
            };
        }

        private string DetermineMirrorState(IssuedCardEntity? physicalCard, List<VirtualCardMirrorEntity> virtualMirrors)
        {
            var hasActivePhysical = physicalCard?.LifecycleStatus == IssuedCardLifecycleStatus.ACTIVE;
            var hasActiveVirtual = virtualMirrors.Any(m => m.TokenStatus == VirtualCardTokenStatus.ACTIVE);

            if (hasActivePhysical && hasActiveVirtual)
                return VirtualCardMirrorState.BOTH;
            if (hasActiveVirtual)
                return VirtualCardMirrorState.VIRTUAL_ONLY;
            if (hasActivePhysical)
                return VirtualCardMirrorState.PHYSICAL_ONLY;

            return "NONE";
        }
    }

    // ============================================================================
    // Supporting Interfaces
    // ============================================================================

    public interface IWalletProvisioningIntegration
    {
        Task<WalletProvisioningResult> ProvisionAsync(WalletProvisioningRequest request);
        Task<WalletOperationResult> SuspendTokenAsync(string tokenRef, string reason);
        Task<WalletOperationResult> ReactivateTokenAsync(string tokenRef);
        Task<WalletOperationResult> DeactivateTokenAsync(string tokenRef, string reason);
    }

    // ============================================================================
    // Request/Response Models
    // ============================================================================

    public class CreateVirtualCardRequest
    {
        public string PhysicalCardExternalId { get; set; } = string.Empty;
        public string? WalletProvider { get; set; }
        public string? WalletAccountId { get; set; }
        public string? DeviceType { get; set; }
        public string? DeviceName { get; set; }
        public string? DeviceId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{PhysicalCardExternalId}|{WalletProvider}|{DeviceType}";
    }

    public class ProvisionToWalletRequest
    {
        public long VirtualMirrorId { get; set; }
        public string WalletProvider { get; set; } = string.Empty;
        public string? WalletAccountId { get; set; }
        public string? DeviceId { get; set; }
        public string? ActivationData { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{VirtualMirrorId}|{WalletProvider}";
    }

    public class SuspendVirtualTokenRequest
    {
        public long VirtualMirrorId { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{VirtualMirrorId}|{Reason}";
    }

    public class ReactivateVirtualTokenRequest
    {
        public long VirtualMirrorId { get; set; }
        public string? Reason { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{VirtualMirrorId}|{Reason}";
    }

    public class DeactivateVirtualTokenRequest
    {
        public long VirtualMirrorId { get; set; }
        public string Reason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{VirtualMirrorId}|{Reason}";
    }

    public class MergeToMirrorGroupRequest
    {
        public long PhysicalCardId { get; set; }
        public string MirrorGroupId { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public long LickTimestamp { get; set; }

        public string GetPayloadForSigning() => $"{PhysicalCardId}|{MirrorGroupId}";
    }

    public class CreateVirtualCardResult
    {
        public bool Success { get; set; }
        public long VirtualMirrorId { get; set; }
        public string MirrorGroupId { get; set; } = string.Empty;
        public string MirrorState { get; set; } = string.Empty;
        public string TokenStatus { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class ProvisionToWalletResult
    {
        public bool Success { get; set; }
        public string TokenStatus { get; set; } = string.Empty;
        public string? LastFourDpan { get; set; }
        public DateTime? ProvisionedAt { get; set; }
        public string? Error { get; set; }
    }

    public class SuspendVirtualTokenResult
    {
        public bool Success { get; set; }
        public string TokenStatus { get; set; } = string.Empty;
        public DateTime? SuspendedAt { get; set; }
        public string? Error { get; set; }
    }

    public class ReactivateVirtualTokenResult
    {
        public bool Success { get; set; }
        public string TokenStatus { get; set; } = string.Empty;
        public string? Error { get; set; }
    }

    public class DeactivateVirtualTokenResult
    {
        public bool Success { get; set; }
        public string TokenStatus { get; set; } = string.Empty;
        public DateTime? DeactivatedAt { get; set; }
        public string? Error { get; set; }
    }

    public class MirrorGroupStatusResult
    {
        public bool Success { get; set; }
        public string MirrorGroupId { get; set; } = string.Empty;
        public string MirrorState { get; set; } = string.Empty;
        public long? PhysicalCardId { get; set; }
        public string? PhysicalCardStatus { get; set; }
        public List<VirtualMirrorInfo> VirtualMirrors { get; set; } = new();
        public string? Error { get; set; }
    }

    public class VirtualMirrorInfo
    {
        public long VirtualMirrorId { get; set; }
        public string TokenStatus { get; set; } = string.Empty;
        public string? WalletProvider { get; set; }
        public string? LastFourDpan { get; set; }
        public string? DeviceType { get; set; }
    }

    public class MergeToMirrorGroupResult
    {
        public bool Success { get; set; }
        public string MirrorState { get; set; } = string.Empty;
        public int VirtualMirrorsUpdated { get; set; }
        public string? Error { get; set; }
    }

    public class WalletProvisioningRequest
    {
        public string ProcessorCardRef { get; set; } = string.Empty;
        public string WalletProvider { get; set; } = string.Empty;
        public string? WalletAccountId { get; set; }
        public string? DeviceId { get; set; }
        public string? ActivationData { get; set; }
    }

    public class WalletProvisioningResult
    {
        public bool Success { get; set; }
        public string? TokenRef { get; set; }
        public string? TokenReferenceId { get; set; }
        public string? TokenExpiryMmyy { get; set; }
        public string? LastFourDpan { get; set; }
        public string? Error { get; set; }
    }

    public class WalletOperationResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
    }
}
