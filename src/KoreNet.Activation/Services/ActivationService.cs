using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Activation.Models;
using KoreNet.Activation.Events;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Common.Fabric.Genesis.Activation;

namespace KoreNet.Activation.Services;

/// <summary>
/// Activation service implementation for Phase 2 state machine operations
/// Version: 7.7.7 - Bank-Grade Ledger Posting Logic
/// 
/// State Machine: GENESIS_LOCKED -> ACTIVATION_PENDING -> ACTIVE
/// Posting only allowed in ACTIVE state
/// All state transitions are auditable with LICK signatures
/// </summary>
public class ActivationService : IActivationService
{
    private readonly ILogger<ActivationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly IUniversalLickService _universalLickService;
    private readonly IActivationEventPublisher _eventPublisher;
    private readonly IActivationRepository _repository;
    private readonly IKoreIdService _koreIdService;

    public ActivationService(
        ILogger<ActivationService> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        IUniversalLickService universalLickService,
        IActivationEventPublisher eventPublisher,
        IActivationRepository repository,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _universalLickService = universalLickService;
        _eventPublisher = eventPublisher;
        _repository = repository;
        _koreIdService = koreIdService;
    }

    public async Task<ActivationResponse> StartActivationAsync(ActivationStartRequest request, CancellationToken ct = default)
    {
        var response = new ActivationResponse
        {
            EpochId = request.EpochId,
            TransitionedAtUtc = DateTime.UtcNow
        };

        try
        {
            _logger.LogInformation(
                "ACTIVATION: Starting activation for epoch {EpochId} initiated by {InitiatedBy}",
                request.EpochId, request.InitiatedBy);

            var currentActivation = await _repository.GetCurrentActivationAsync(request.EpochId, ct);
            var currentState = currentActivation?.CurrentState ?? Common.Fabric.Genesis.Activation.ActivationState.GENESIS_LOCKED;

            if (!ActivationStateTransitions.IsValidTransition(
                MapToLocalState(currentState), 
                Models.ActivationState.ACTIVATION_PENDING))
            {
                response.Success = false;
                response.ErrorCode = "INVALID_TRANSITION";
                response.ErrorMessage = $"Cannot start activation from state {currentState}. Must be in GENESIS_LOCKED state.";
                response.PreviousState = MapToLocalState(currentState);
                response.CurrentState = MapToLocalState(currentState);

                await PublishFailedEvent(request.EpochId, currentState, 
                    Common.Fabric.Genesis.Activation.ActivationState.ACTIVATION_PENDING, 
                    response.ErrorCode, response.ErrorMessage, request.InitiatedBy, request.CorrelationId);

                return response;
            }

            var activationId = GenerateActivationId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payload = $"{activationId}:{request.EpochId}:{currentState}:ACTIVATION_PENDING:{timestamp}";
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "activation", ct);
            var auditHash = ComputeAuditHash(activationId, request.EpochId, currentState.ToString(), "ACTIVATION_PENDING", timestamp);

            var newActivation = new Common.Fabric.Genesis.Activation.ActivationRecord
            {
                ActivationId = activationId,
                EpochId = request.EpochId,
                CurrentState = Common.Fabric.Genesis.Activation.ActivationState.ACTIVATION_PENDING,
                PreviousState = currentState,
                CreatedAtUtc = DateTime.UtcNow,
                LastTransitionAtUtc = DateTime.UtcNow,
                TransitionedBy = request.InitiatedBy,
                TransitionReason = request.Reason,
                LickSignature = lickResult.Signature,
                LickTimestamp = timestamp.ToString(),
                Metadata = request.Metadata
            };

            await _repository.InsertActivationAsync(newActivation, ct);

            await _auditTrail.LogAsync("Activation.Started", new
            {
                activationId,
                request.EpochId,
                fromState = currentState.ToString(),
                toState = "ACTIVATION_PENDING",
                initiatedBy = request.InitiatedBy,
                reason = request.Reason,
                requireHumanAck = request.RequireHumanAck,
                auditHash,
                timestamp
            });

            var startedEvent = new ActivationStartedEvent
            {
                ActivationId = activationId,
                EpochId = request.EpochId,
                PreviousState = MapToLocalState(currentState),
                CurrentState = Models.ActivationState.ACTIVATION_PENDING,
                InitiatedBy = request.InitiatedBy,
                Reason = request.Reason,
                RequiresHumanAck = request.RequireHumanAck,
                CorrelationId = request.CorrelationId,
                AuditHash = auditHash,
                Metadata = request.Metadata
            };

            await _eventPublisher.PublishActivationStartedAsync(startedEvent, ct);

            response.Success = true;
            response.ActivationId = activationId;
            response.PreviousState = MapToLocalState(currentState);
            response.CurrentState = Models.ActivationState.ACTIVATION_PENDING;
            response.LickSignature = lickResult.Signature;
            response.AuditHash = auditHash;

            _logger.LogInformation(
                "ACTIVATION: Epoch {EpochId} transitioned from {FromState} to ACTIVATION_PENDING",
                request.EpochId, currentState);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACTIVATION: Failed to start activation for epoch {EpochId}", request.EpochId);

            response.Success = false;
            response.ErrorCode = "ACTIVATION_START_FAILED";
            response.ErrorMessage = ex.Message;

            await _auditTrail.LogAsync("Activation.StartFailed", new
            {
                request.EpochId,
                error = ex.Message,
                timestamp = DateTime.UtcNow
            });

            return response;
        }
    }

    public async Task<ActivationResponse> CompleteActivationAsync(ActivationCompleteRequest request, CancellationToken ct = default)
    {
        var response = new ActivationResponse
        {
            EpochId = request.EpochId,
            TransitionedAtUtc = DateTime.UtcNow
        };

        try
        {
            _logger.LogInformation(
                "ACTIVATION: Completing activation for epoch {EpochId} by {CompletedBy}",
                request.EpochId, request.CompletedBy);

            if (request.AuthorizedSigners == null || request.AuthorizedSigners.Length < 2)
            {
                response.Success = false;
                response.ErrorCode = "INSUFFICIENT_SIGNERS";
                response.ErrorMessage = "Minimum 2 authorized signers required to complete activation";
                return response;
            }

            var currentActivation = await _repository.GetCurrentActivationAsync(request.EpochId, ct);
            if (currentActivation == null)
            {
                response.Success = false;
                response.ErrorCode = "ACTIVATION_NOT_FOUND";
                response.ErrorMessage = $"No activation record found for epoch {request.EpochId}";
                return response;
            }

            var currentState = currentActivation.CurrentState;

            if (!ActivationStateTransitions.IsValidTransition(
                MapToLocalState(currentState), 
                Models.ActivationState.ACTIVE))
            {
                response.Success = false;
                response.ErrorCode = "INVALID_TRANSITION";
                response.ErrorMessage = $"Cannot complete activation from state {currentState}. Must be in ACTIVATION_PENDING state.";
                response.PreviousState = MapToLocalState(currentState);
                response.CurrentState = MapToLocalState(currentState);

                await PublishFailedEvent(request.EpochId, currentState, 
                    Common.Fabric.Genesis.Activation.ActivationState.ACTIVE, 
                    response.ErrorCode, response.ErrorMessage, request.CompletedBy, request.CorrelationId);

                return response;
            }

            var activationId = GenerateActivationId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payload = $"{activationId}:{request.EpochId}:{currentState}:ACTIVE:{timestamp}:{string.Join(",", request.AuthorizedSigners)}";
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(payload, "activation", ct);
            var auditHash = ComputeAuditHash(activationId, request.EpochId, currentState.ToString(), "ACTIVE", timestamp);

            var newActivation = new Common.Fabric.Genesis.Activation.ActivationRecord
            {
                ActivationId = activationId,
                EpochId = request.EpochId,
                CurrentState = Common.Fabric.Genesis.Activation.ActivationState.ACTIVE,
                PreviousState = currentState,
                CreatedAtUtc = DateTime.UtcNow,
                ActivatedAtUtc = DateTime.UtcNow,
                LastTransitionAtUtc = DateTime.UtcNow,
                TransitionedBy = request.CompletedBy,
                TransitionReason = request.Reason,
                LickSignature = lickResult.Signature,
                LickTimestamp = timestamp.ToString(),
                Metadata = request.Metadata
            };

            await _repository.InsertActivationAsync(newActivation, ct);

            await _auditTrail.LogAsync("Activation.Completed", new
            {
                activationId,
                request.EpochId,
                fromState = currentState.ToString(),
                toState = "ACTIVE",
                completedBy = request.CompletedBy,
                reason = request.Reason,
                authorizedSigners = request.AuthorizedSigners,
                postingEnabled = true,
                auditHash,
                timestamp
            });

            var completedEvent = new ActivationCompletedEvent
            {
                ActivationId = activationId,
                EpochId = request.EpochId,
                PreviousState = MapToLocalState(currentState),
                CurrentState = Models.ActivationState.ACTIVE,
                CompletedBy = request.CompletedBy,
                Reason = request.Reason,
                AuthorizedSigners = request.AuthorizedSigners,
                ActivatedAtUtc = DateTime.UtcNow,
                PostingEnabled = true,
                CorrelationId = request.CorrelationId,
                AuditHash = auditHash,
                Metadata = request.Metadata
            };

            await _eventPublisher.PublishActivationCompletedAsync(completedEvent, ct);

            response.Success = true;
            response.ActivationId = activationId;
            response.PreviousState = MapToLocalState(currentState);
            response.CurrentState = Models.ActivationState.ACTIVE;
            response.LickSignature = lickResult.Signature;
            response.AuditHash = auditHash;

            _logger.LogInformation(
                "ACTIVATION: Epoch {EpochId} activated successfully. Posting is now ENABLED.",
                request.EpochId);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACTIVATION: Failed to complete activation for epoch {EpochId}", request.EpochId);

            response.Success = false;
            response.ErrorCode = "ACTIVATION_COMPLETE_FAILED";
            response.ErrorMessage = ex.Message;

            await _auditTrail.LogAsync("Activation.CompleteFailed", new
            {
                request.EpochId,
                error = ex.Message,
                timestamp = DateTime.UtcNow
            });

            return response;
        }
    }

    public async Task<ActivationStatusResponse> GetActivationStatusAsync(string epochId, CancellationToken ct = default)
    {
        var currentActivation = await _repository.GetCurrentActivationAsync(epochId, ct);

        if (currentActivation == null)
        {
            return new ActivationStatusResponse
            {
                EpochId = epochId,
                CurrentState = Models.ActivationState.GENESIS_LOCKED,
                PostingEnabled = false,
                LastTransitionAtUtc = DateTime.UtcNow
            };
        }

        return new ActivationStatusResponse
        {
            EpochId = epochId,
            CurrentState = MapToLocalState(currentActivation.CurrentState),
            ActivatedAtUtc = currentActivation.ActivatedAtUtc,
            LastTransitionAtUtc = currentActivation.LastTransitionAtUtc ?? DateTime.UtcNow,
            TransitionedBy = currentActivation.TransitionedBy,
            PostingEnabled = currentActivation.CurrentState == Common.Fabric.Genesis.Activation.ActivationState.ACTIVE,
            LickSignature = currentActivation.LickSignature
        };
    }

    public async Task<List<ActivationHistoryEntry>> GetActivationHistoryAsync(string epochId, int limit = 100, CancellationToken ct = default)
    {
        var history = await _repository.GetActivationHistoryAsync(epochId, limit, ct);

        return history.Select(h => new ActivationHistoryEntry
        {
            ActivationId = h.ActivationId,
            EpochId = h.EpochId,
            FromState = h.PreviousState.HasValue ? MapToLocalState(h.PreviousState.Value) : Models.ActivationState.GENESIS_LOCKED,
            ToState = MapToLocalState(h.CurrentState),
            TransitionedAtUtc = h.LastTransitionAtUtc ?? h.CreatedAtUtc,
            TransitionedBy = h.TransitionedBy,
            Reason = h.TransitionReason,
            AuditHash = h.LickSignature
        }).ToList();
    }

    public async Task<bool> IsPostingAllowedAsync(string epochId, CancellationToken ct = default)
    {
        var currentActivation = await _repository.GetCurrentActivationAsync(epochId, ct);
        return currentActivation?.CurrentState == Common.Fabric.Genesis.Activation.ActivationState.ACTIVE;
    }

    public async Task<ActivationResponse> SuspendActivationAsync(string epochId, string suspendedBy, string reason, CancellationToken ct = default)
    {
        var response = new ActivationResponse
        {
            EpochId = epochId,
            TransitionedAtUtc = DateTime.UtcNow
        };

        try
        {
            var currentActivation = await _repository.GetCurrentActivationAsync(epochId, ct);
            if (currentActivation == null || currentActivation.CurrentState != Common.Fabric.Genesis.Activation.ActivationState.ACTIVE)
            {
                response.Success = false;
                response.ErrorCode = "INVALID_STATE";
                response.ErrorMessage = "Can only suspend from ACTIVE state";
                return response;
            }

            var activationId = GenerateActivationId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(
                $"{activationId}:{epochId}:ACTIVE:SUSPENDED:{timestamp}", "activation", ct);

            var newActivation = new Common.Fabric.Genesis.Activation.ActivationRecord
            {
                ActivationId = activationId,
                EpochId = epochId,
                CurrentState = Common.Fabric.Genesis.Activation.ActivationState.SUSPENDED,
                PreviousState = Common.Fabric.Genesis.Activation.ActivationState.ACTIVE,
                CreatedAtUtc = DateTime.UtcNow,
                LastTransitionAtUtc = DateTime.UtcNow,
                TransitionedBy = suspendedBy,
                TransitionReason = reason,
                LickSignature = lickResult.Signature,
                LickTimestamp = timestamp.ToString()
            };

            await _repository.InsertActivationAsync(newActivation, ct);

            await _auditTrail.LogAsync("Activation.Suspended", new
            {
                activationId,
                epochId,
                suspendedBy,
                reason,
                postingDisabled = true,
                timestamp
            });

            var suspendedEvent = new ActivationSuspendedEvent
            {
                ActivationId = activationId,
                EpochId = epochId,
                SuspendedBy = suspendedBy,
                Reason = reason,
                PostingDisabled = true
            };

            await _eventPublisher.PublishAsync(suspendedEvent, ct);

            response.Success = true;
            response.ActivationId = activationId;
            response.PreviousState = Models.ActivationState.ACTIVE;
            response.CurrentState = Models.ActivationState.SUSPENDED;
            response.LickSignature = lickResult.Signature;

            _logger.LogWarning("ACTIVATION: Epoch {EpochId} SUSPENDED. Posting is now DISABLED.", epochId);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACTIVATION: Failed to suspend epoch {EpochId}", epochId);
            response.Success = false;
            response.ErrorCode = "SUSPEND_FAILED";
            response.ErrorMessage = ex.Message;
            return response;
        }
    }

    public async Task<ActivationResponse> ResumeActivationAsync(string epochId, string resumedBy, string reason, CancellationToken ct = default)
    {
        var response = new ActivationResponse
        {
            EpochId = epochId,
            TransitionedAtUtc = DateTime.UtcNow
        };

        try
        {
            var currentActivation = await _repository.GetCurrentActivationAsync(epochId, ct);
            if (currentActivation == null || currentActivation.CurrentState != Common.Fabric.Genesis.Activation.ActivationState.SUSPENDED)
            {
                response.Success = false;
                response.ErrorCode = "INVALID_STATE";
                response.ErrorMessage = "Can only resume from SUSPENDED state";
                return response;
            }

            var activationId = GenerateActivationId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(
                $"{activationId}:{epochId}:SUSPENDED:ACTIVE:{timestamp}", "activation", ct);

            var newActivation = new Common.Fabric.Genesis.Activation.ActivationRecord
            {
                ActivationId = activationId,
                EpochId = epochId,
                CurrentState = Common.Fabric.Genesis.Activation.ActivationState.ACTIVE,
                PreviousState = Common.Fabric.Genesis.Activation.ActivationState.SUSPENDED,
                CreatedAtUtc = DateTime.UtcNow,
                ActivatedAtUtc = DateTime.UtcNow,
                LastTransitionAtUtc = DateTime.UtcNow,
                TransitionedBy = resumedBy,
                TransitionReason = reason,
                LickSignature = lickResult.Signature,
                LickTimestamp = timestamp.ToString()
            };

            await _repository.InsertActivationAsync(newActivation, ct);

            await _auditTrail.LogAsync("Activation.Resumed", new
            {
                activationId,
                epochId,
                resumedBy,
                reason,
                postingEnabled = true,
                timestamp
            });

            var stateChangedEvent = new ActivationStateChangedEvent
            {
                ActivationId = activationId,
                EpochId = epochId,
                PreviousState = Models.ActivationState.SUSPENDED,
                CurrentState = Models.ActivationState.ACTIVE,
                TransitionedBy = resumedBy,
                Reason = reason,
                PostingEnabled = true
            };

            await _eventPublisher.PublishActivationStateChangedAsync(stateChangedEvent, ct);

            response.Success = true;
            response.ActivationId = activationId;
            response.PreviousState = Models.ActivationState.SUSPENDED;
            response.CurrentState = Models.ActivationState.ACTIVE;
            response.LickSignature = lickResult.Signature;

            _logger.LogInformation("ACTIVATION: Epoch {EpochId} RESUMED. Posting is now ENABLED.", epochId);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACTIVATION: Failed to resume epoch {EpochId}", epochId);
            response.Success = false;
            response.ErrorCode = "RESUME_FAILED";
            response.ErrorMessage = ex.Message;
            return response;
        }
    }

    public async Task<ActivationResponse> DeactivateAsync(string epochId, string deactivatedBy, string reason, CancellationToken ct = default)
    {
        var response = new ActivationResponse
        {
            EpochId = epochId,
            TransitionedAtUtc = DateTime.UtcNow
        };

        try
        {
            var currentActivation = await _repository.GetCurrentActivationAsync(epochId, ct);
            if (currentActivation == null)
            {
                response.Success = false;
                response.ErrorCode = "ACTIVATION_NOT_FOUND";
                response.ErrorMessage = $"No activation record found for epoch {epochId}";
                return response;
            }

            var currentState = currentActivation.CurrentState;
            if (currentState == Common.Fabric.Genesis.Activation.ActivationState.DEACTIVATED)
            {
                response.Success = false;
                response.ErrorCode = "ALREADY_DEACTIVATED";
                response.ErrorMessage = "Epoch is already deactivated";
                return response;
            }

            var activationId = GenerateActivationId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(
                $"{activationId}:{epochId}:{currentState}:DEACTIVATED:{timestamp}", "activation", ct);

            var newActivation = new Common.Fabric.Genesis.Activation.ActivationRecord
            {
                ActivationId = activationId,
                EpochId = epochId,
                CurrentState = Common.Fabric.Genesis.Activation.ActivationState.DEACTIVATED,
                PreviousState = currentState,
                CreatedAtUtc = DateTime.UtcNow,
                LastTransitionAtUtc = DateTime.UtcNow,
                TransitionedBy = deactivatedBy,
                TransitionReason = reason,
                LickSignature = lickResult.Signature,
                LickTimestamp = timestamp.ToString()
            };

            await _repository.InsertActivationAsync(newActivation, ct);

            await _auditTrail.LogAsync("Activation.Deactivated", new
            {
                activationId,
                epochId,
                fromState = currentState.ToString(),
                deactivatedBy,
                reason,
                timestamp
            });

            var deactivatedEvent = new ActivationDeactivatedEvent
            {
                ActivationId = activationId,
                EpochId = epochId,
                DeactivatedBy = deactivatedBy,
                Reason = reason,
                DeactivatedAtUtc = DateTime.UtcNow
            };

            await _eventPublisher.PublishAsync(deactivatedEvent, ct);

            response.Success = true;
            response.ActivationId = activationId;
            response.PreviousState = MapToLocalState(currentState);
            response.CurrentState = Models.ActivationState.DEACTIVATED;
            response.LickSignature = lickResult.Signature;

            _logger.LogWarning("ACTIVATION: Epoch {EpochId} DEACTIVATED permanently.", epochId);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ACTIVATION: Failed to deactivate epoch {EpochId}", epochId);
            response.Success = false;
            response.ErrorCode = "DEACTIVATE_FAILED";
            response.ErrorMessage = ex.Message;
            return response;
        }
    }

    private async Task PublishFailedEvent(string epochId, 
        Common.Fabric.Genesis.Activation.ActivationState fromState, 
        Common.Fabric.Genesis.Activation.ActivationState toState, 
        string errorCode, string errorMessage, string attemptedBy, string? correlationId)
    {
        var failedEvent = new ActivationFailedEvent
        {
            EpochId = epochId,
            AttemptedFromState = MapToLocalState(fromState),
            AttemptedToState = MapToLocalState(toState),
            ErrorCode = errorCode,
            ErrorMessage = errorMessage,
            AttemptedBy = attemptedBy,
            CorrelationId = correlationId
        };

        await _eventPublisher.PublishActivationFailedAsync(failedEvent);
    }

    private static Models.ActivationState MapToLocalState(Common.Fabric.Genesis.Activation.ActivationState state)
    {
        return state switch
        {
            Common.Fabric.Genesis.Activation.ActivationState.GENESIS_LOCKED => Models.ActivationState.GENESIS_LOCKED,
            Common.Fabric.Genesis.Activation.ActivationState.ACTIVATION_PENDING => Models.ActivationState.ACTIVATION_PENDING,
            Common.Fabric.Genesis.Activation.ActivationState.ACTIVE => Models.ActivationState.ACTIVE,
            Common.Fabric.Genesis.Activation.ActivationState.SUSPENDED => Models.ActivationState.SUSPENDED,
            Common.Fabric.Genesis.Activation.ActivationState.DEACTIVATED => Models.ActivationState.DEACTIVATED,
            _ => Models.ActivationState.GENESIS_LOCKED
        };
    }

    private string GenerateActivationId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
        return $"ACT-{timestamp}-{random}";
    }

    private string ComputeAuditHash(string activationId, string epochId, string fromState, string toState, long timestamp)
    {
        var data = $"{activationId}:{epochId}:{fromState}:{toState}:{timestamp}";
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(data);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
