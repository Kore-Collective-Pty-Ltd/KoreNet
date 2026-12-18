using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;

namespace KoreNet.Ledger.Core.Services;

/// <summary>
/// Promotion Engine implementation for the financial state machine.
/// Enforces strict state transitions: Event -> Recognized -> Legally Pending -> Promoted -> Settled -> Immutable
/// NO BYPASS PATHS ALLOWED.
/// </summary>
public class PromotionEngine : IPromotionEngine
{
    private readonly ILogger<PromotionEngine> _logger;
    private readonly ILedgerRepository _ledgerRepository;
    private readonly IAuditService _auditService;
    private readonly ISigningService _signingService;
    
    private static readonly Dictionary<PromotionState, PromotionState> ValidTransitions = new()
    {
        { PromotionState.EVENT, PromotionState.RECOGNIZED },
        { PromotionState.RECOGNIZED, PromotionState.LEGALLY_PENDING },
        { PromotionState.LEGALLY_PENDING, PromotionState.PROMOTED },
        { PromotionState.PROMOTED, PromotionState.SETTLED },
        { PromotionState.SETTLED, PromotionState.IMMUTABLE }
    };
    
    private static readonly HashSet<PromotionState> TerminalStates = new()
    {
        PromotionState.IMMUTABLE,
        PromotionState.REJECTED
    };
    
    public PromotionEngine(
        ILogger<PromotionEngine> logger,
        ILedgerRepository ledgerRepository,
        IAuditService auditService,
        ISigningService signingService)
    {
        _logger = logger;
        _ledgerRepository = ledgerRepository;
        _auditService = auditService;
        _signingService = signingService;
    }
    
    public async Task<PromotionResult> PromoteAsync(Guid entryId, string promotedBy, string? reason = null)
    {
        _logger.LogInformation("Attempting to promote entry {EntryId} by {PromotedBy}", entryId, promotedBy);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        var validation = await ValidatePromotionAsync(entryId);
        if (!validation.CanPromote)
        {
            _logger.LogWarning("Promotion validation failed for entry {EntryId}: {Reasons}", 
                entryId, string.Join(", ", validation.BlockingReasons));
            
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "VALIDATION_FAILED",
                ErrorMessage = string.Join("; ", validation.BlockingReasons),
                Warnings = validation.Warnings
            };
        }
        
        var previousState = entry.PromotionState;
        var nextState = GetNextState(previousState);
        
        if (nextState == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = previousState,
                NewState = previousState,
                ErrorCode = "NO_NEXT_STATE",
                ErrorMessage = $"No valid next state from {previousState}"
            };
        }

        // TRUTH CONTROL: SETTLED and IMMUTABLE are internal ledger outcomes.
        // Under the settlement-truth contract no internal "settled" or
        // "finalised" outcome may advance the workflow without a durable
        // internal-outcome decision naming the next authorised action.
        // Absent, conflicting or ambiguous authority fails closed — the
        // entry is not mutated.
        if (nextState.Value is PromotionState.SETTLED or PromotionState.IMMUTABLE)
        {
            var paymentId = LedgerTruthGuards.PaymentIdentityFor(entry.KoreId, entry.Uetr, entry.Id);
            var scope = $"LedgerPromotion:{nextState.Value}";
            var action = $"PROMOTE_{nextState.Value}";
            var truthVerdict = await LedgerTruthGuards.AuthorizePromotionAsync(
                paymentId, scope, action,
                string.IsNullOrEmpty(entry.EntryHash) ? entry.Id.ToString() : entry.EntryHash,
                promotedBy, CancellationToken.None);

            if (!truthVerdict.Allowed)
            {
                _logger.LogWarning(
                    "Settlement-truth guard denied promotion of entry {EntryId} to {NewState}: {Code} — {Detail}",
                    entryId, nextState.Value, truthVerdict.Code, truthVerdict.Detail);

                return new PromotionResult
                {
                    Success = false,
                    EntryId = entryId,
                    PreviousState = previousState,
                    NewState = previousState,
                    ErrorCode = "TRUTH_GUARD_DENIED",
                    ErrorMessage = $"Settlement-truth guard denied promotion to {nextState.Value}: {truthVerdict.Code} — {truthVerdict.Detail}",
                    Warnings = validation.Warnings
                };
            }
        }

        entry.PromotionState = nextState.Value;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = promotedBy;
        
        UpdateTimestamps(entry, nextState.Value);
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = previousState,
            ToState = nextState.Value,
            ActorId = promotedBy,
            ActorName = promotedBy,
            Reason = reason,
            TransitionHash = ComputeTransitionHash(entry, previousState, nextState.Value)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = entryId,
            EventType = AuditEventType.ENTRY_PROMOTED,
            ActorId = promotedBy,
            ActorName = promotedBy,
            Description = $"Entry promoted from {previousState} to {nextState.Value}",
            OldValue = previousState.ToString(),
            NewValue = nextState.Value.ToString()
        });
        
        _logger.LogInformation("Successfully promoted entry {EntryId} from {PreviousState} to {NewState}", 
            entryId, previousState, nextState.Value);
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = previousState,
            NewState = nextState.Value,
            PromotedBy = promotedBy,
            Warnings = validation.Warnings,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<PromotionValidationResult> ValidatePromotionAsync(Guid entryId)
    {
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionValidationResult
            {
                CanPromote = false,
                EntryId = entryId,
                BlockingReasons = new List<string> { "Entry not found" }
            };
        }
        
        var result = new PromotionValidationResult
        {
            EntryId = entryId,
            CurrentState = entry.PromotionState,
            NextState = GetNextState(entry.PromotionState)
        };
        
        if (TerminalStates.Contains(entry.PromotionState))
        {
            result.BlockingReasons.Add($"Entry is in terminal state: {entry.PromotionState}");
            return result;
        }
        
        if (entry.PromotionState == PromotionState.SUSPENDED)
        {
            result.BlockingReasons.Add("Entry is suspended and must be resumed before promotion");
            return result;
        }
        
        if (entry.PromotionState == PromotionState.MANUAL_REVIEW)
        {
            result.BlockingReasons.Add("Entry is pending manual review");
            return result;
        }
        
        if (!ValidTransitions.ContainsKey(entry.PromotionState))
        {
            result.BlockingReasons.Add($"No valid transition from state: {entry.PromotionState}");
            return result;
        }
        
        switch (entry.PromotionState)
        {
            case PromotionState.EVENT:
                ValidateEventToRecognized(entry, result);
                break;
            case PromotionState.RECOGNIZED:
                ValidateRecognizedToLegallyPending(entry, result);
                break;
            case PromotionState.LEGALLY_PENDING:
                await ValidateLegallyPendingToPromoted(entry, result);
                break;
            case PromotionState.PROMOTED:
                await ValidatePromotedToSettledAsync(entry, result);
                break;
            case PromotionState.SETTLED:
                ValidateSettledToImmutable(entry, result);
                break;
        }
        
        result.CanPromote = result.BlockingReasons.Count == 0;
        return result;
    }
    
    public async Task<PromotionState> GetPromotionStateAsync(Guid entryId)
    {
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        return entry?.PromotionState ?? throw new InvalidOperationException($"Entry {entryId} not found");
    }
    
    public PromotionState? GetNextState(PromotionState currentState)
    {
        return ValidTransitions.TryGetValue(currentState, out var nextState) ? nextState : null;
    }
    
    public bool IsValidTransition(PromotionState from, PromotionState to)
    {
        if (to == PromotionState.REJECTED || to == PromotionState.SUSPENDED || to == PromotionState.MANUAL_REVIEW)
        {
            return !TerminalStates.Contains(from);
        }
        
        return ValidTransitions.TryGetValue(from, out var validNext) && validNext == to;
    }
    
    public async Task<PromotionResult> RejectAsync(Guid entryId, string rejectedBy, string reason)
    {
        _logger.LogWarning("Rejecting entry {EntryId} by {RejectedBy}: {Reason}", entryId, rejectedBy, reason);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        if (TerminalStates.Contains(entry.PromotionState))
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "TERMINAL_STATE",
                ErrorMessage = $"Cannot reject entry in terminal state: {entry.PromotionState}"
            };
        }
        
        var previousState = entry.PromotionState;
        entry.PromotionState = PromotionState.REJECTED;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = rejectedBy;
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = previousState,
            ToState = PromotionState.REJECTED,
            ActorId = rejectedBy,
            ActorName = rejectedBy,
            Reason = reason,
            TransitionHash = ComputeTransitionHash(entry, previousState, PromotionState.REJECTED)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = entryId,
            EventType = AuditEventType.ENTRY_VOIDED,
            ActorId = rejectedBy,
            ActorName = rejectedBy,
            Description = $"Entry rejected: {reason}",
            OldValue = previousState.ToString(),
            NewValue = PromotionState.REJECTED.ToString()
        });
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = previousState,
            NewState = PromotionState.REJECTED,
            PromotedBy = rejectedBy,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<PromotionResult> SuspendAsync(Guid entryId, string suspendedBy, string reason)
    {
        _logger.LogWarning("Suspending entry {EntryId} by {SuspendedBy}: {Reason}", entryId, suspendedBy, reason);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        if (TerminalStates.Contains(entry.PromotionState))
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "TERMINAL_STATE",
                ErrorMessage = $"Cannot suspend entry in terminal state: {entry.PromotionState}"
            };
        }
        
        var previousState = entry.PromotionState;
        
        entry.Metadata = JsonSerializer.Serialize(new { SuspendedFromState = previousState.ToString() });
        entry.PromotionState = PromotionState.SUSPENDED;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = suspendedBy;
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = previousState,
            ToState = PromotionState.SUSPENDED,
            ActorId = suspendedBy,
            ActorName = suspendedBy,
            Reason = reason,
            TransitionHash = ComputeTransitionHash(entry, previousState, PromotionState.SUSPENDED)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = previousState,
            NewState = PromotionState.SUSPENDED,
            PromotedBy = suspendedBy,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<PromotionResult> ResumeAsync(Guid entryId, string resumedBy, string? reason = null)
    {
        _logger.LogInformation("Resuming entry {EntryId} by {ResumedBy}", entryId, resumedBy);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        if (entry.PromotionState != PromotionState.SUSPENDED)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "NOT_SUSPENDED",
                ErrorMessage = "Entry is not in suspended state"
            };
        }
        
        PromotionState previousState = PromotionState.EVENT;
        if (!string.IsNullOrEmpty(entry.Metadata))
        {
            try
            {
                var metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(entry.Metadata);
                if (metadata != null && metadata.TryGetValue("SuspendedFromState", out var stateStr))
                {
                    Enum.TryParse<PromotionState>(stateStr, out previousState);
                }
            }
            catch
            {
            }
        }
        
        entry.PromotionState = previousState;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = resumedBy;
        entry.Metadata = null;
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = PromotionState.SUSPENDED,
            ToState = previousState,
            ActorId = resumedBy,
            ActorName = resumedBy,
            Reason = reason ?? "Resumed from suspension",
            TransitionHash = ComputeTransitionHash(entry, PromotionState.SUSPENDED, previousState)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = PromotionState.SUSPENDED,
            NewState = previousState,
            PromotedBy = resumedBy,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<PromotionResult> RequestManualReviewAsync(Guid entryId, string requestedBy, string reason)
    {
        _logger.LogInformation("Requesting manual review for entry {EntryId} by {RequestedBy}: {Reason}", 
            entryId, requestedBy, reason);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        if (TerminalStates.Contains(entry.PromotionState))
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "TERMINAL_STATE",
                ErrorMessage = $"Cannot request review for entry in terminal state: {entry.PromotionState}"
            };
        }
        
        var previousState = entry.PromotionState;
        
        entry.Metadata = JsonSerializer.Serialize(new { ReviewFromState = previousState.ToString(), ReviewReason = reason });
        entry.PromotionState = PromotionState.MANUAL_REVIEW;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = requestedBy;
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = previousState,
            ToState = PromotionState.MANUAL_REVIEW,
            ActorId = requestedBy,
            ActorName = requestedBy,
            Reason = reason,
            TransitionHash = ComputeTransitionHash(entry, previousState, PromotionState.MANUAL_REVIEW)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = previousState,
            NewState = PromotionState.MANUAL_REVIEW,
            PromotedBy = requestedBy,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<PromotionResult> CompleteManualReviewAsync(Guid entryId, string reviewedBy, bool approved, string? comments = null)
    {
        _logger.LogInformation("Completing manual review for entry {EntryId} by {ReviewedBy}, Approved: {Approved}", 
            entryId, reviewedBy, approved);
        
        var entry = await _ledgerRepository.GetEntryAsync(entryId);
        if (entry == null)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                ErrorCode = "ENTRY_NOT_FOUND",
                ErrorMessage = $"Entry with ID {entryId} not found"
            };
        }
        
        if (entry.PromotionState != PromotionState.MANUAL_REVIEW)
        {
            return new PromotionResult
            {
                Success = false,
                EntryId = entryId,
                PreviousState = entry.PromotionState,
                NewState = entry.PromotionState,
                ErrorCode = "NOT_IN_REVIEW",
                ErrorMessage = "Entry is not in manual review state"
            };
        }
        
        PromotionState previousState = PromotionState.EVENT;
        if (!string.IsNullOrEmpty(entry.Metadata))
        {
            try
            {
                var metadata = JsonSerializer.Deserialize<Dictionary<string, string>>(entry.Metadata);
                if (metadata != null && metadata.TryGetValue("ReviewFromState", out var stateStr))
                {
                    Enum.TryParse<PromotionState>(stateStr, out previousState);
                }
            }
            catch
            {
            }
        }
        
        PromotionState newState;
        if (approved)
        {
            newState = GetNextState(previousState) ?? previousState;
        }
        else
        {
            newState = PromotionState.REJECTED;
        }
        
        entry.PromotionState = newState;
        entry.ModifiedAtUtc = DateTime.UtcNow;
        entry.ModifiedBy = reviewedBy;
        entry.Metadata = null;
        
        if (approved)
        {
            UpdateTimestamps(entry, newState);
        }
        
        var historyEntry = new PromotionHistoryEntry
        {
            EntryId = entryId,
            FromState = PromotionState.MANUAL_REVIEW,
            ToState = newState,
            ActorId = reviewedBy,
            ActorName = reviewedBy,
            Reason = approved ? "Manual review approved" : "Manual review rejected",
            Comments = comments,
            TransitionHash = ComputeTransitionHash(entry, PromotionState.MANUAL_REVIEW, newState)
        };
        
        historyEntry.LickSignature = await _signingService.SignAsync(historyEntry.TransitionHash);
        
        await _ledgerRepository.UpdateEntryAsync(entry);
        await _ledgerRepository.AddPromotionHistoryAsync(historyEntry);
        
        await _auditService.LogEventAsync(new AuditRecord
        {
            EntryId = entryId,
            EventType = approved ? AuditEventType.APPROVAL_GRANTED : AuditEventType.APPROVAL_DENIED,
            ActorId = reviewedBy,
            ActorName = reviewedBy,
            Description = $"Manual review {(approved ? "approved" : "rejected")}: {comments}",
            OldValue = PromotionState.MANUAL_REVIEW.ToString(),
            NewValue = newState.ToString()
        });
        
        return new PromotionResult
        {
            Success = true,
            EntryId = entryId,
            PreviousState = PromotionState.MANUAL_REVIEW,
            NewState = newState,
            PromotedBy = reviewedBy,
            AuditReference = historyEntry.Id.ToString()
        };
    }
    
    public async Task<List<PromotionHistoryEntry>> GetPromotionHistoryAsync(Guid entryId)
    {
        return await _ledgerRepository.GetPromotionHistoryAsync(entryId);
    }
    
    public async Task<BatchPromotionResult> PromoteBatchAsync(List<Guid> entryIds, string promotedBy)
    {
        var result = new BatchPromotionResult
        {
            TotalCount = entryIds.Count,
            StartedAtUtc = DateTime.UtcNow
        };
        
        foreach (var entryId in entryIds)
        {
            var promotionResult = await PromoteAsync(entryId, promotedBy);
            result.Results.Add(promotionResult);
            
            if (promotionResult.Success)
                result.SuccessCount++;
            else
                result.FailureCount++;
        }
        
        result.CompletedAtUtc = DateTime.UtcNow;
        return result;
    }
    
    private void ValidateEventToRecognized(LedgerEntry entry, PromotionValidationResult result)
    {
        if (entry.Amount <= 0)
        {
            result.BlockingReasons.Add("Entry amount must be positive");
        }
        
        if (string.IsNullOrEmpty(entry.SourceAccountId))
        {
            result.BlockingReasons.Add("Source account ID is required");
        }
        
        if (string.IsNullOrEmpty(entry.TargetAccountId))
        {
            result.BlockingReasons.Add("Target account ID is required");
        }
        
        if (string.IsNullOrEmpty(entry.Currency))
        {
            result.BlockingReasons.Add("Currency is required");
        }
        
        if (entry.RecognitionState != RecognitionState.UNRECOGNIZED && entry.RecognitionState != RecognitionState.PENDING)
        {
            result.Warnings.Add($"Entry already has recognition state: {entry.RecognitionState}");
        }
    }
    
    private void ValidateRecognizedToLegallyPending(LedgerEntry entry, PromotionValidationResult result)
    {
        if (entry.RecognitionState != RecognitionState.FULL && entry.RecognitionState != RecognitionState.PARTIAL)
        {
            result.BlockingReasons.Add($"Entry must be recognized before legal pending. Current: {entry.RecognitionState}");
        }
        
        if (entry.LegalStatus != LegalStatus.DRAFT && entry.LegalStatus != LegalStatus.PENDING_RECOGNITION)
        {
            result.Warnings.Add($"Unexpected legal status for this transition: {entry.LegalStatus}");
        }
    }
    
    private async Task ValidateLegallyPendingToPromoted(LedgerEntry entry, PromotionValidationResult result)
    {
        if (entry.LegalStatus != LegalStatus.PENDING_RECOGNITION && entry.LegalStatus != LegalStatus.RECOGNIZED)
        {
            result.BlockingReasons.Add($"Entry must have legal recognition. Current: {entry.LegalStatus}");
        }
        
        var mandate = await _ledgerRepository.GetApplicableMandateAsync(entry);
        if (mandate != null && mandate.RequiresDualControl)
        {
            var approvalCount = entry.Approvals.Count(a => a.IsApproved);
            if (approvalCount < mandate.RequiredSignatures)
            {
                result.BlockingReasons.Add($"Requires {mandate.RequiredSignatures} approvals, has {approvalCount}");
                result.RequiresApproval = true;
                result.RequiredApprovalRoles = mandate.RequiredRoles;
                result.PendingApprovals = approvalCount;
                result.RequiredApprovals = mandate.RequiredSignatures;
            }
        }
    }
    
    private async Task ValidatePromotedToSettledAsync(LedgerEntry entry, PromotionValidationResult result)
    {
        if (entry.Layer != LedgerLayer.RECOGNITION)
        {
            result.Warnings.Add($"Entry should be in Recognition layer for settlement. Current: {entry.Layer}");
        }

        if (string.IsNullOrEmpty(entry.EntryHash))
        {
            result.BlockingReasons.Add("Entry hash is required for settlement");
        }

        // TRUTH CONTROL: SETTLED is a settlement claim. Under the
        // settlement-truth contract it requires an independently recorded
        // settlement evidence fact (RailSettlement or DestinationPosting)
        // for the payment identity — transport acks, internal postings and
        // bare assertions never satisfy it. Absent evidence fails closed:
        // the entry stays PROMOTED and keeps reconciling.
        var paymentId = LedgerTruthGuards.PaymentIdentityFor(entry.KoreId, entry.Uetr, entry.Id);
        if (!await LedgerTruthGuards.HasSettlementEvidenceAsync(paymentId))
        {
            result.BlockingReasons.Add(
                $"No settlement evidence fact (RailSettlement/DestinationPosting) recorded for payment '{paymentId}'; " +
                "promotion to SETTLED fails closed under the settlement-truth contract");
        }
    }
    
    private void ValidateSettledToImmutable(LedgerEntry entry, PromotionValidationResult result)
    {
        if (entry.SettledAtUtc == null)
        {
            result.BlockingReasons.Add("Entry must have settlement timestamp");
        }
        
        if (entry.Layer != LedgerLayer.SETTLEMENT)
        {
            result.BlockingReasons.Add($"Entry must be in Settlement layer. Current: {entry.Layer}");
        }
        
        if (string.IsNullOrEmpty(entry.MerkleRoot))
        {
            result.Warnings.Add("Merkle root not set - will be computed during sealing");
        }
    }
    
    private void UpdateTimestamps(LedgerEntry entry, PromotionState newState)
    {
        var now = DateTime.UtcNow;
        
        switch (newState)
        {
            case PromotionState.RECOGNIZED:
                entry.RecognizedAtUtc = now;
                entry.RecognitionState = RecognitionState.FULL;
                break;
            case PromotionState.LEGALLY_PENDING:
                entry.LegalStatus = LegalStatus.PENDING_RECOGNITION;
                break;
            case PromotionState.PROMOTED:
                entry.PromotedAtUtc = now;
                entry.LegalStatus = LegalStatus.RECOGNIZED;
                entry.Layer = LedgerLayer.RECOGNITION;
                break;
            case PromotionState.SETTLED:
                entry.SettledAtUtc = now;
                entry.Layer = LedgerLayer.SETTLEMENT;
                break;
            case PromotionState.IMMUTABLE:
                entry.ImmutableAtUtc = now;
                entry.LegalStatus = LegalStatus.SEALED;
                break;
        }
    }
    
    private static string ComputeTransitionHash(LedgerEntry entry, PromotionState from, PromotionState to)
    {
        var data = new
        {
            EntryId = entry.Id,
            From = from.ToString(),
            To = to.ToString(),
            Timestamp = DateTime.UtcNow.ToString("O"),
            EntryHash = entry.EntryHash
        };
        
        var json = JsonSerializer.Serialize(data);
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(json));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
